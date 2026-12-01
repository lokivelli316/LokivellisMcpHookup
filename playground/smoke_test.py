#!/usr/bin/env python3
import json
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
required = [
    ROOT / "index.html",
    ROOT / "app.js",
    ROOT / "config.json",
    ROOT / "wterm.html",
    ROOT / "wterm-live.js",
    ROOT / "wterm_e2e.mjs",
    ROOT.parent / "assets" / "mcp-burger-hero.jpg",
    ROOT.parent / "bridge" / "server.py",
    ROOT.parent / "bridge" / "supabase_lane.py",
    ROOT.parent / "bridge" / "test_bridge.py",
    ROOT.parent / "bridge" / "test_supabase_lane.py",
]
missing = [str(p.relative_to(ROOT.parent)) for p in required if not p.exists()]
if missing:
    raise SystemExit("missing required files: " + ", ".join(missing))

cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
if cfg.get("schema") != "lvx-sister-stack-playground/1":
    raise SystemExit("unexpected schema")
if cfg.get("channel") != "lvx.sister-stack.v1":
    raise SystemExit("unexpected channel")
if cfg.get("rules", {}).get("browser_secrets") is not False:
    raise SystemExit("browser_secrets must remain false")

mods = cfg.get("modules", [])
ids = [m["id"] for m in mods]
if len(ids) != len(set(ids)):
    raise SystemExit("duplicate module ids")
required_ids = {
    "mcp-hookup", "omega-v6", "cross-seed", "forge-control",
    "supabase-mailbox", "second-brain", "wterm", "termux-pty-bridge",
}
if not required_ids.issubset(ids):
    raise SystemExit("required module records missing")

class IDs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if "id" in data:
            self.ids.append(data["id"])

p = IDs()
p.feed((ROOT / "index.html").read_text(encoding="utf-8"))
if len(p.ids) != len(set(p.ids)):
    raise SystemExit("duplicate HTML ids")

js = (ROOT / "app.js").read_text(encoding="utf-8")
for token in [
    "lvx.sister-stack.v1", "BroadcastChannel", "LVX_NATIVE_BRIDGE",
    "registerTerminal", "postMessage", "/bridge/forge/projects",
    "/bridge/brain/search", "/bridge/mailbox/poll",
]:
    if token not in js:
        raise SystemExit(f"missing app.js contract token: {token}")

wterm_js = (ROOT / "wterm-live.js").read_text(encoding="utf-8")
for token in [
    "@wterm/dom@0.6.1", "@wterm/just-bash@0.6.1", "just-bash@3.6.0",
    "browser-sandbox", "registerTerminal",
]:
    if token not in wterm_js:
        raise SystemExit(f"missing wterm-live.js contract token: {token}")

bridge_py = (ROOT.parent / "bridge" / "server.py").read_text(encoding="utf-8")
for token in [
    "127.0.0.1:8796", "X-Forge-Token", "forge.action",
    "ALLOWED_FORGE_ACTIONS", "control_token", "SupabaseLane",
    "/bridge/mailbox/poll", "/bridge/brain/search",
]:
    if token not in bridge_py:
        raise SystemExit(f"missing bridge/server.py contract token: {token}")

supa_py = (ROOT.parent / "bridge" / "supabase_lane.py").read_text(encoding="utf-8")
for token in [
    "SupabaseLane", "mailbox_poll", "mailbox_deposit",
    "second_brain_search", "second_brain_remember",
]:
    if token not in supa_py:
        raise SystemExit(f"missing Supabase lane contract token: {token}")

print(f"PASS: playground static contract; modules={len(mods)} ids={len(p.ids)}")
print("PASS: wterm browser contract")
print("PASS: Forge bridge contract")
print("PASS: Supabase mailbox/brain contract")
