from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

MAX_RESPONSE = 2_000_000


def validate_origin(value: str) -> str:
    if not value:
        return ""
    parsed = urllib.parse.urlsplit(value.rstrip("/"))
    loopback = parsed.hostname in {"127.0.0.1", "localhost", "::1"}
    if parsed.scheme not in ({"http", "https"} if loopback else {"https"}):
        raise ValueError("Supabase origin must use HTTPS except loopback tests")
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Supabase origin must be a plain origin")
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))


class SupabaseLane:
    def __init__(self, url: str, publishable_key: str, access_token: str):
        self.url = validate_origin(url)
        self.publishable_key = publishable_key.strip()
        self.access_token = access_token.strip()

    @property
    def configured(self) -> bool:
        return bool(self.url and self.publishable_key and self.access_token)

    def status(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "url_configured": bool(self.url),
            "publishable_key_configured": bool(self.publishable_key),
            "access_token_configured": bool(self.access_token),
        }

    def rpc(self, name: str, payload: dict[str, Any]) -> Any:
        if not self.configured:
            raise PermissionError("Supabase seat lane is HOLD: URL, publishable key and authenticated seat token are required")
        if not name.replace("_", "").isalnum():
            raise ValueError("invalid RPC name")
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        req = urllib.request.Request(
            f"{self.url}/rest/v1/rpc/{name}",
            data=body,
            method="POST",
            headers={
                "apikey": self.publishable_key,
                "authorization": f"Bearer {self.access_token}",
                "content-type": "application/json",
                "accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                raw = resp.read(MAX_RESPONSE + 1)
                if len(raw) > MAX_RESPONSE:
                    raise ValueError("Supabase response too large")
                return json.loads(raw or b"null")
        except urllib.error.HTTPError as exc:
            detail = exc.read(200_000).decode("utf-8", "replace")
            raise RuntimeError(f"Supabase HTTP {exc.code}: {detail}") from None
        except urllib.error.URLError as exc:
            raise ConnectionError(f"Supabase unavailable: {exc.reason}") from None

    def poll(self, limit: int = 20) -> Any:
        return self.rpc("mailbox_poll", {"p_limit": max(1, min(int(limit), 100))})

    def deposit(self, recipient_id: str, payload: dict[str, Any], dedup_key: str) -> Any:
        if not recipient_id or not isinstance(payload, dict) or not dedup_key:
            raise ValueError("recipient_id, payload object and dedup_key are required")
        if not payload.get("kind"):
            raise ValueError("mailbox payload requires kind")
        return self.rpc("mailbox_deposit", {
            "p_recipient_id": recipient_id,
            "p_payload": payload,
            "p_dedup_key": dedup_key,
        })

    def brain_search(self, query: str, namespace: str | None = None, limit: int = 20) -> Any:
        if not query or not query.strip():
            raise ValueError("query required")
        return self.rpc("second_brain_search", {
            "p_query": query,
            "p_namespace": namespace or None,
            "p_limit": max(1, min(int(limit), 100)),
        })

    def brain_remember(
        self,
        content: str,
        title: str | None = None,
        namespace: str = "global",
        kind: str = "note",
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        visibility: str = "shared",
    ) -> Any:
        if not content or not content.strip():
            raise ValueError("content required")
        if visibility not in {"shared", "private"}:
            raise ValueError("visibility must be shared or private")
        return self.rpc("second_brain_remember", {
            "p_content": content,
            "p_title": title,
            "p_namespace": namespace or "global",
            "p_kind": kind or "note",
            "p_tags": tags or [],
            "p_metadata": metadata or {},
            "p_source_uri": None,
            "p_source_ref": None,
            "p_mailbox_event_id": None,
            "p_visibility": visibility,
        })
