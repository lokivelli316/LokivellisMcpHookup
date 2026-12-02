#!/usr/bin/env python3
from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import server as bridge
from supabase_lane import SupabaseLane

SECRET = "test-forge-token-do-not-use"


class FakeForge(BaseHTTPRequestHandler):
    seen_token = None

    def log_message(self, *args):
        pass

    def _json(self, value):
        data = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/status":
            return self._json({
                "ok": True,
                "version": "0.1.0",
                "control_token": SECRET,
            })
        if self.path == "/api/projects":
            return self._json([
                {"id": "demo", "state": "LIVE", "profile": "static"}
            ])
        if self.path == "/api/projects/demo/health":
            return self._json({"status": "ONLINE"})
        self.send_error(404)

    def do_POST(self):
        FakeForge.seen_token = self.headers.get("X-Forge-Token")
        n = int(self.headers.get("Content-Length", "0") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        return self._json({
            "ok": True,
            "path": self.path,
            "body": body,
        })


class BridgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        bridge.DATA = Path(cls.tmp.name) / "data"
        bridge.RECEIPTS = bridge.DATA / "receipts.jsonl"

        cls.forge = ThreadingHTTPServer(("127.0.0.1", 0), FakeForge)
        threading.Thread(
            target=cls.forge.serve_forever,
            daemon=True,
        ).start()

        origin = f"http://127.0.0.1:{cls.forge.server_port}"
        proxy = bridge.ForgeProxy(origin, SECRET)
        supabase = SupabaseLane("", "", "")

        def handler(*args, **kwargs):
            return bridge.BridgeHandler(
                *args,
                repo_root=Path(cls.tmp.name),
                forge=proxy,
                supabase=supabase,
                **kwargs,
            )

        cls.api = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(
            target=cls.api.serve_forever,
            daemon=True,
        ).start()
        cls.base = f"http://127.0.0.1:{cls.api.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.api.shutdown()
        cls.api.server_close()
        cls.forge.shutdown()
        cls.forge.server_close()
        cls.tmp.cleanup()

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=3) as response:
            return json.loads(response.read())

    def post(self, path, obj):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(obj).encode(),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=3) as response:
            return json.loads(response.read())

    def raw_post(self, path, body=b"{}", headers=None):
        req = urllib.request.Request(self.base + path, data=body, method="POST", headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=3) as response:
                return response.status
        except urllib.error.HTTPError as error:
            return error.code

    def test_websites_cannot_drive_forge_through_the_bridge(self):
        """Regression: a page on any site could open a Forge tunnel with the injected token."""
        FakeForge.seen_token = None
        attacks = [
            {"Content-Type": "text/plain", "Origin": "https://evil.example"},           # no-cors form-style POST
            {"Content-Type": "text/plain"},                                               # simple POST, Origin stripped
            {"Content-Type": "application/json", "Origin": "https://evil.example"},     # CORS attempt
            {"Content-Type": "application/json", "Sec-Fetch-Site": "cross-site"},        # no-cors w/o Origin
            {"Content-Type": "application/json", "Host": "rebind.evil.example"},        # DNS rebinding
        ]
        for headers in attacks:
            self.assertIn(self.raw_post("/bridge/forge/projects/demo/tunnel/start", headers=headers), (403, 415), headers)
        self.assertIsNone(FakeForge.seen_token, "Forge must never be reached by a cross-site request")
        # the playground itself (same origin, JSON) still works
        same = {"Content-Type": "application/json", "Origin": self.base, "Sec-Fetch-Site": "same-origin"}
        self.assertEqual(self.raw_post("/bridge/forge/projects/demo/start", headers=same), 200)

    def test_status_redacts_forge_token_and_supabase_values(self):
        data = self.get("/bridge/status")
        raw = json.dumps(data)
        self.assertTrue(data["ok"])
        self.assertNotIn(SECRET, raw)
        self.assertNotIn("control_token", raw)
        self.assertFalse(data["supabase"]["configured"])
        self.assertNotIn("Bearer ", raw)
        self.assertNotIn('"apikey"', raw)

    def test_projects_and_health(self):
        self.assertEqual(
            self.get("/bridge/forge/projects")["projects"][0]["id"],
            "demo",
        )
        self.assertEqual(
            self.get("/bridge/forge/projects/demo/health")["health"]["status"],
            "ONLINE",
        )

    def test_bounded_mutation_injects_token_server_side(self):
        data = self.post("/bridge/forge/projects/demo/start", {})
        self.assertTrue(data["ok"])
        self.assertEqual(FakeForge.seen_token, SECRET)

    def test_envelope_routes_forge_action_and_writes_receipt(self):
        env = {
            "namespace": "lvx.sister-stack.v1",
            "version": 1,
            "event_id": "evt-1",
            "correlation_id": "corr-1",
            "source": "operator",
            "target": "forge",
            "kind": "forge.action",
            "payload": {
                "project_id": "demo",
                "action": "start",
                "body": {},
            },
        }
        data = self.post("/bridge/lvx/envelope", env)
        self.assertTrue(data["ok"])

        lines = bridge.RECEIPTS.read_text().splitlines()
        self.assertGreaterEqual(len(lines), 2)
        self.assertIn('"state":"accepted"', lines[0])
        self.assertIn('"state":"forge_result"', lines[1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
