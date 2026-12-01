#!/usr/bin/env python3
"""Supabase mailbox + second-brain client. Python 3 stdlib only.

Required environment:
  SUPABASE_URL
  SUPABASE_PUBLISHABLE_KEY
  SUPABASE_ACCESS_TOKEN

The access token must be an authenticated user JWT whose app_metadata.seat_id
matches a row in mailbox.seats. No service-role key is required or accepted.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
TOKEN = os.environ.get("SUPABASE_ACCESS_TOKEN", "")

class ApiError(RuntimeError):
    pass

def require_env():
    missing = [n for n, v in (
        ("SUPABASE_URL", URL),
        ("SUPABASE_PUBLISHABLE_KEY", KEY),
        ("SUPABASE_ACCESS_TOKEN", TOKEN),
    ) if not v]
    if missing:
        raise ApiError("missing environment: " + ", ".join(missing))
    parts = urllib.parse.urlsplit(URL)
    if parts.scheme != "https" or not parts.hostname or parts.query or parts.fragment:
        raise ApiError("SUPABASE_URL must be a plain https origin")

def rpc(name, payload):
    require_env()
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{URL}/rest/v1/rpc/{name}",
        data=body,
        method="POST",
        headers={
            "apikey": KEY,
            "authorization": f"Bearer {TOKEN}",
            "content-type": "application/json",
            "accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        raise ApiError(f"HTTP {e.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiError(f"request failed: {e}") from None
    return json.loads(raw or b"null")

def parse_json(value):
    try:
        obj = json.loads(value)
    except json.JSONDecodeError as e:
        raise ApiError(f"invalid JSON: {e}") from None
    if not isinstance(obj, dict):
        raise ApiError("payload JSON must be an object")
    return obj

def main():
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest="cmd", required=True)

    d = sp.add_parser("deposit")
    d.add_argument("--to", required=True)
    d.add_argument("--kind", required=True)
    d.add_argument("--json", default="{}")
    d.add_argument("--dedup", required=True)

    poll = sp.add_parser("poll")
    poll.add_argument("--limit", type=int, default=20)

    claim = sp.add_parser("claim")
    claim.add_argument("--limit", type=int, default=1)
    claim.add_argument("--lease-seconds", type=int, default=30)

    ack = sp.add_parser("ack")
    ack.add_argument("event_id")

    nack = sp.add_parser("nack")
    nack.add_argument("event_id")
    nack.add_argument("--dead-letter", action="store_true")

    rem = sp.add_parser("remember")
    rem.add_argument("--content", required=True)
    rem.add_argument("--title")
    rem.add_argument("--namespace", default="global")
    rem.add_argument("--kind", default="note")
    rem.add_argument("--tags", default="")
    rem.add_argument("--metadata", default="{}")
    rem.add_argument("--source-uri")
    rem.add_argument("--source-ref")
    rem.add_argument("--mailbox-event-id")
    rem.add_argument("--private", action="store_true")

    sea = sp.add_parser("search")
    sea.add_argument("query")
    sea.add_argument("--namespace")
    sea.add_argument("--limit", type=int, default=20)

    get = sp.add_parser("get")
    get.add_argument("id")

    args = p.parse_args()

    if args.cmd == "deposit":
        payload = parse_json(args.json)
        payload["kind"] = args.kind
        out = rpc("mailbox_deposit", {
            "p_recipient_id": args.to,
            "p_payload": payload,
            "p_dedup_key": args.dedup,
        })
    elif args.cmd == "poll":
        out = rpc("mailbox_poll", {"p_limit": args.limit})
    elif args.cmd == "claim":
        out = rpc("mailbox_claim_next", {
            "p_lease_seconds": args.lease_seconds,
            "p_limit": args.limit,
        })
    elif args.cmd == "ack":
        out = rpc("mailbox_ack", {"p_event_id": args.event_id})
    elif args.cmd == "nack":
        out = rpc("mailbox_nack", {
            "p_event_id": args.event_id,
            "p_dead_letter": args.dead_letter,
        })
    elif args.cmd == "remember":
        metadata = parse_json(args.metadata)
        tags = [x.strip() for x in args.tags.split(",") if x.strip()]
        out = rpc("second_brain_remember", {
            "p_content": args.content,
            "p_title": args.title,
            "p_namespace": args.namespace,
            "p_kind": args.kind,
            "p_tags": tags,
            "p_metadata": metadata,
            "p_source_uri": args.source_uri,
            "p_source_ref": args.source_ref,
            "p_mailbox_event_id": args.mailbox_event_id,
            "p_visibility": "private" if args.private else "shared",
        })
    elif args.cmd == "search":
        out = rpc("second_brain_search", {
            "p_query": args.query,
            "p_namespace": args.namespace,
            "p_limit": args.limit,
        })
    else:
        out = rpc("second_brain_get", {"p_id": args.id})

    print(json.dumps(out, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    try:
        main()
    except (ApiError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        raise SystemExit(1)
