#!/usr/bin/env python3
"""CI-only fake of the read-only Forge surface used by browser acceptance."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 8796
FAKE_TOKEN = "ci-fake-forge-token-must-be-redacted"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("[fake-forge] " + (fmt % args))

    def send_json(self, status, value):
        data = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/status":
            return self.send_json(200, {
                "ok": True,
                "version": "ci-fake",
                "control_token": FAKE_TOKEN,
            })
        if self.path == "/api/projects":
            return self.send_json(200, [{
                "id": "ci-demo",
                "name": "CI Demo",
                "state": "LIVE",
                "profile": "static",
                "port": 9999,
                "port_listening": False,
                "process": {"running": False, "owned": False},
            }])
        if self.path == "/api/projects/ci-demo/health":
            return self.send_json(200, {"status": "ONLINE", "source": "ci-fake"})
        return self.send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        return self.send_json(403, {
            "ok": False,
            "error": "CI fake is read-only; mutation lane must stay HOLD without a bridge token",
        })


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
