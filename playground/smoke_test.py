#!/usr/bin/env python3
import json
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
required = [
    ROOT / "index.html",
    ROOT / "app.js",
    ROOT / "config.json",
    ROOT.parent / "assets" / "mcp-burger-hero.png",
]
missing = [str(p.relative_to(ROOT.parent)) for p in required if not p.exists()]
if missing:
    raise SystemExit("missing required files: " + ", ".join(missing))

cfg = json.loads((ROOT / "config.json").read_text())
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
if not {"mcp-hookup","omega-v6","cross-seed","forge-control","supabase-mailbox","second-brain","wterm"}.issubset(ids):
    raise SystemExit("required module records missing")

class IDs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids.append(d["id"])

p = IDs()
p.feed((ROOT / "index.html").read_text())
if len(p.ids) != len(set(p.ids)):
    raise SystemExit("duplicate HTML ids")

js = (ROOT / "app.js").read_text()
for token in ["lvx.sister-stack.v1","BroadcastChannel","LVX_NATIVE_BRIDGE","registerTerminal","postMessage"]:
    if token not in js:
        raise SystemExit(f"missing JS contract token: {token}")

print(f"PASS: playground static contract; modules={len(mods)} ids={len(p.ids)}")
