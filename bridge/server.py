#!/usr/bin/env python3
"""Loopback Sister Stack bridge.

Serves the repository and exposes bounded same-origin adapters to the existing
Termux Forge Control Plane and Supabase mailbox/second-brain RPCs.

Browser code never receives the Forge control token, Supabase access token, or
Supabase publishable key.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from supabase_lane import SupabaseLane

VERSION = "0.2.0"
NAMESPACE = "lvx.sister-stack.v1"
ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parent / "data"
RECEIPTS = DATA / "receipts.jsonl"
MAX_BODY = 1_000_000
PROJECT_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
ALLOWED_FORGE_ACTIONS = {
    "state",
    "start",
    "stop",
    "tunnel/start",
    "tunnel/stop",
    "open",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_token(explicit: str | None, token_file: str | None) -> str:
    if explicit:
        return explicit.strip()

    env = os.environ.get("FORGE_CONTROL_TOKEN", "").strip()
    if env:
        return env

    candidate = token_file or os.environ.get("FORGE_TOKEN_FILE", "")
    if candidate:
        path = Path(os.path.expandvars(os.path.expanduser(candidate))).resolve()
        if path.is_file():
            return path.read_text(encoding="utf-8").strip()

    return ""


def validate_forge_origin(value: str) -> str:
    parsed = urllib.parse.urlsplit(value.rstrip("/"))
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Forge origin must be loopback HTTP")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Forge origin must be a plain loopback origin")
    if not parsed.port:
        raise ValueError("Forge origin must include a port")
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))


def require_project_id(value: Any) -> str:
    if not isinstance(value, str) or not PROJECT_RE.fullmatch(value):
        raise ValueError("invalid project_id")
    return value


def validate_envelope(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("envelope must be an object")
    if value.get("namespace") != NAMESPACE or value.get("version") != 1:
        raise ValueError("unsupported envelope namespace/version")

    for field in ("event_id", "correlation_id", "source", "target", "kind"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            raise ValueError(f"envelope field required: {field}")

    payload = value.get("payload")
    if payload is None:
        value["payload"] = {}
    elif not isinstance(payload, dict):
        raise ValueError("envelope payload must be an object")

    return value


def append_receipt(
    event_id: str,
    correlation_id: str,
    state: str,
    detail: dict[str, Any],
) -> dict[str, Any]:
    DATA.mkdir(parents=True, exist_ok=True)
    row = {
        "receipt_id": secrets.token_urlsafe(12),
        "event_id": event_id,
        "correlation_id": correlation_id,
        "state": state,
        "at": now_iso(),
        "detail": detail,
    }
    with RECEIPTS.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
    return row


class ForgeProxy:
    def __init__(self, origin: str, token: str):
        self.origin = validate_forge_origin(origin)
        self.token = token

    def request(
        self,
        path: str,
        method: str = "GET",
        payload: dict[str, Any] | None = None,
    ) -> Any:
        if not path.startswith("/api/"):
            raise ValueError("Forge proxy path must be /api/*")

        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json"}

        if body is not None:
            headers["Content-Type"] = "application/json"

        if method != "GET":
            if not self.token:
                raise PermissionError(
                    "Forge mutation token is not configured in the bridge"
                )
            headers["X-Forge-Token"] = self.token

        req = urllib.request.Request(
            self.origin + path,
            data=body,
            method=method,
            headers=headers,
        )

        try:
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                raw = resp.read(MAX_BODY + 1)
                if len(raw) > MAX_BODY:
                    raise ValueError("Forge response too large")
                return json.loads(raw or b"null")
        except urllib.error.HTTPError as exc:
            raw = exc.read(MAX_BODY).decode("utf-8", "replace")
            raise RuntimeError(f"Forge HTTP {exc.code}: {raw}") from None
        except urllib.error.URLError as exc:
            raise ConnectionError(f"Forge unavailable: {exc.reason}") from None

    def status(self) -> Any:
        value = self.request("/api/status")
        if isinstance(value, dict):
            value = dict(value)
            value.pop("control_token", None)
        return value

    def projects(self) -> Any:
        return self.request("/api/projects")

    def health(self, project_id: str) -> Any:
        pid = require_project_id(project_id)
        return self.request(
            f"/api/projects/{urllib.parse.quote(pid, safe='')}/health"
        )

    def action(
        self,
        project_id: str,
        action: str,
        payload: dict[str, Any],
    ) -> Any:
        pid = require_project_id(project_id)
        if action not in ALLOWED_FORGE_ACTIONS:
            raise ValueError("unsupported Forge action")

        safe_action = "/".join(
            urllib.parse.quote(part, safe="") for part in action.split("/")
        )
        return self.request(
            f"/api/projects/{urllib.parse.quote(pid, safe='')}/{safe_action}",
            method="POST",
            payload=payload,
        )


class BridgeHandler(SimpleHTTPRequestHandler):
    server_version = "LVXSisterStackBridge/" + VERSION

    def __init__(
        self,
        *args: Any,
        repo_root: Path,
        forge: ForgeProxy,
        supabase: SupabaseLane,
        **kwargs: Any,
    ):
        self.repo_root = repo_root
        self.forge = forge
        self.supabase = supabase
        super().__init__(*args, directory=str(repo_root), **kwargs)

    def log_message(self, fmt: str, *args: Any) -> None:
        print("[lvx-bridge] " + (fmt % args))

    def _json(self, status: int, payload: Any) -> None:
        data = json.dumps(
            payload,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length < 0 or length > MAX_BODY:
            raise ValueError("request too large")
        raw = self.rfile.read(length) if length else b"{}"
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("JSON object required")
        return value

    def _error(self, exc: Exception) -> None:
        if isinstance(exc, ValueError):
            self._json(400, {"ok": False, "error": str(exc)})
        elif isinstance(exc, PermissionError):
            self._json(503, {"ok": False, "error": str(exc)})
        elif isinstance(exc, (ConnectionError, RuntimeError)):
            self._json(502, {"ok": False, "error": str(exc)})
        else:
            self._json(
                500,
                {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
            )

    def _request_guard(self, method: str) -> bool:
        """Only this machine's own pages and local tools may drive the bridge.

        The bridge injects the Forge token and the seat JWT server-side, so any
        request it accepts acts with those credentials. Loopback binding alone
        does not stop a website open in the phone's browser from sending one
        (no-cors POST, or DNS rebinding), so every /bridge/ call must:
          - be addressed to a loopback Host (blocks DNS rebinding),
          - come from the bridge's own origin when a browser sends an Origin,
          - not be a cross-site no-cors request (Sec-Fetch-Site),
          - carry Content-Type: application/json when it has a body (POST).
        Local CLI/MCP callers send no Origin and pass unchanged.
        """
        host = (self.headers.get("Host") or "").strip().lower()
        hostname = host[1:].split("]")[0] if host.startswith("[") else host.rsplit(":", 1)[0]
        if hostname not in {"127.0.0.1", "localhost", "::1"}:
            self._json(403, {"ok": False, "error": "bridge only answers requests addressed to loopback"})
            return False
        origin = self.headers.get("Origin")
        if origin and origin.lower() != f"http://{host}":
            self._json(403, {"ok": False, "error": "cross-origin request refused"})
            return False
        if not origin and self.headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin"):
            self._json(403, {"ok": False, "error": "cross-site request refused"})
            return False
        if method == "POST":
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype != "application/json":
                self._json(415, {"ok": False, "error": "Content-Type must be application/json"})
                return False
        return True

    def do_GET(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/bridge/") and not self._request_guard("GET"):
            return

        try:
            if path == "/bridge/status":
                forge_status = None
                forge_error = None
                try:
                    forge_status = self.forge.status()
                except Exception as exc:
                    forge_error = str(exc)

                return self._json(
                    200,
                    {
                        "ok": True,
                        "version": VERSION,
                        "namespace": NAMESPACE,
                        "forge_origin": self.forge.origin,
                        "forge_mutations_configured": bool(self.forge.token),
                        "forge_status": forge_status,
                        "forge_error": forge_error,
                        "supabase": self.supabase.status(),
                    },
                )

            if path == "/bridge/forge/status":
                return self._json(
                    200,
                    {"ok": True, "forge": self.forge.status()},
                )

            if path == "/bridge/forge/projects":
                return self._json(
                    200,
                    {"ok": True, "projects": self.forge.projects()},
                )

            if path.startswith("/bridge/forge/projects/") and path.endswith("/health"):
                parts = path.strip("/").split("/")
                if len(parts) != 5:
                    raise ValueError("invalid health route")
                project_id = urllib.parse.unquote(parts[3])
                return self._json(
                    200,
                    {"ok": True, "health": self.forge.health(project_id)},
                )

            if path == "/bridge/supabase/status":
                return self._json(
                    200,
                    {"ok": True, "supabase": self.supabase.status()},
                )

            if path == "/bridge/receipts":
                rows: list[Any] = []
                if RECEIPTS.is_file():
                    for line in RECEIPTS.read_text(
                        encoding="utf-8"
                    ).splitlines()[-200:]:
                        try:
                            rows.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
                return self._json(
                    200,
                    {"ok": True, "receipts": rows},
                )

            return super().do_GET()
        except Exception as exc:
            self._error(exc)

    def do_POST(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if not self._request_guard("POST"):
            return

        try:
            body = self._body()

            if path == "/bridge/mailbox/poll":
                result = self.supabase.poll(body.get("limit", 20))
                return self._json(200, {"ok": True, "result": result})

            if path == "/bridge/mailbox/deposit":
                result = self.supabase.deposit(
                    body.get("recipient_id", ""),
                    body.get("payload") or {},
                    body.get("dedup_key", ""),
                )
                return self._json(200, {"ok": True, "result": result})

            if path == "/bridge/brain/search":
                result = self.supabase.brain_search(
                    body.get("query", ""),
                    body.get("namespace"),
                    body.get("limit", 20),
                )
                return self._json(200, {"ok": True, "result": result})

            if path == "/bridge/brain/remember":
                result = self.supabase.brain_remember(
                    body.get("content", ""),
                    title=body.get("title"),
                    namespace=body.get("namespace") or "global",
                    kind=body.get("kind") or "note",
                    tags=body.get("tags")
                    if isinstance(body.get("tags"), list)
                    else [],
                    metadata=body.get("metadata")
                    if isinstance(body.get("metadata"), dict)
                    else {},
                    visibility=body.get("visibility") or "shared",
                )
                return self._json(200, {"ok": True, "result": result})

            if path == "/bridge/lvx/envelope":
                envelope = validate_envelope(body)
                receipt = append_receipt(
                    envelope["event_id"],
                    envelope["correlation_id"],
                    "accepted",
                    {
                        "kind": envelope["kind"],
                        "source": envelope["source"],
                        "target": envelope["target"],
                    },
                )

                result = None
                kind = envelope["kind"]
                payload = envelope["payload"]

                if kind == "forge.action":
                    project_id = require_project_id(payload.get("project_id"))
                    action = payload.get("action")
                    if not isinstance(action, str):
                        raise ValueError("forge.action requires action")
                    action_body = payload.get("body") or {}
                    if not isinstance(action_body, dict):
                        raise ValueError("forge.action body must be an object")

                    result = self.forge.action(
                        project_id,
                        action,
                        action_body,
                    )
                    append_receipt(
                        envelope["event_id"],
                        envelope["correlation_id"],
                        "forge_result",
                        {
                            "project_id": project_id,
                            "action": action,
                            "ok": True,
                        },
                    )

                elif kind == "mailbox.deposit":
                    result = self.supabase.deposit(
                        payload.get("recipient_id", ""),
                        payload.get("payload") or {},
                        payload.get("dedup_key", ""),
                    )
                    append_receipt(
                        envelope["event_id"],
                        envelope["correlation_id"],
                        "mailbox_result",
                        {"ok": True},
                    )

                elif kind == "brain.remember":
                    result = self.supabase.brain_remember(
                        payload.get("content", ""),
                        title=payload.get("title"),
                        namespace=payload.get("namespace") or "global",
                        kind=payload.get("memory_kind") or "note",
                        tags=payload.get("tags")
                        if isinstance(payload.get("tags"), list)
                        else [],
                        metadata=payload.get("metadata")
                        if isinstance(payload.get("metadata"), dict)
                        else {},
                        visibility=payload.get("visibility") or "shared",
                    )
                    append_receipt(
                        envelope["event_id"],
                        envelope["correlation_id"],
                        "brain_result",
                        {"ok": True},
                    )

                return self._json(
                    200,
                    {
                        "ok": True,
                        "receipt": receipt,
                        "result": result,
                    },
                )

            if path.startswith("/bridge/forge/projects/"):
                parts = path.strip("/").split("/")
                if len(parts) < 5:
                    raise ValueError("invalid Forge action route")
                project_id = urllib.parse.unquote(parts[3])
                action = "/".join(parts[4:])
                result = self.forge.action(project_id, action, body)
                return self._json(
                    200,
                    {"ok": True, "result": result},
                )

            return self._json(
                404,
                {"ok": False, "error": "unknown bridge route"},
            )

        except json.JSONDecodeError:
            self._json(400, {"ok": False, "error": "invalid JSON"})
        except Exception as exc:
            self._error(exc)


def run(
    bind: str,
    port: int,
    forge_origin: str,
    forge_token: str,
    forge_token_file: str | None,
    repo_root: Path,
) -> None:
    if bind not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("bridge refuses non-loopback bind")

    token = load_token(forge_token, forge_token_file)
    forge = ForgeProxy(forge_origin, token)
    supabase = SupabaseLane(
        os.environ.get("SUPABASE_URL", ""),
        os.environ.get("SUPABASE_PUBLISHABLE_KEY", ""),
        os.environ.get("SUPABASE_ACCESS_TOKEN", ""),
    )

    handler = partial(
        BridgeHandler,
        repo_root=repo_root,
        forge=forge,
        supabase=supabase,
    )
    server = ThreadingHTTPServer((bind, port), handler)

    print(f"LVX SISTER STACK BRIDGE v{VERSION}")
    print(f"Playground: http://127.0.0.1:{port}/playground/")
    print(f"Forge: {forge.origin}")
    print(
        "Forge mutations: "
        + ("CONFIGURED" if token else "HOLD (no server-side token configured)")
    )
    print(
        "Supabase seat lane: "
        + (
            "CONFIGURED"
            if supabase.configured
            else "HOLD (seat credentials not configured)"
        )
    )

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--forge-origin",
        default=os.environ.get("FORGE_ORIGIN", "http://127.0.0.1:8796"),
    )
    parser.add_argument("--forge-token", default="")
    parser.add_argument("--forge-token-file", default="")
    parser.add_argument("--repo-root", default=str(ROOT))
    args = parser.parse_args()

    run(
        args.bind,
        args.port,
        args.forge_origin,
        args.forge_token,
        args.forge_token_file or None,
        Path(args.repo_root).resolve(),
    )


if __name__ == "__main__":
    main()
