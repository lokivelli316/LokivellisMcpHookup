#!/usr/bin/env python3
from __future__ import annotations
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from supabase_lane import SupabaseLane

PUB = "test-publishable-key"
JWT = "test-seat-jwt"

class FakeSupabase(BaseHTTPRequestHandler):
    calls=[]
    def log_message(self,*args): pass
    def do_POST(self):
        n=int(self.headers.get("Content-Length","0") or 0)
        body=json.loads(self.rfile.read(n) or b"{}")
        FakeSupabase.calls.append({
            "path":self.path,
            "apikey":self.headers.get("apikey"),
            "authorization":self.headers.get("authorization"),
            "body":body,
        })
        data=json.dumps({"ok":True,"rpc":self.path.rsplit("/",1)[-1],"echo":body}).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

class SupabaseLaneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api=ThreadingHTTPServer(("127.0.0.1",0),FakeSupabase)
        threading.Thread(target=cls.api.serve_forever,daemon=True).start()
        cls.lane=SupabaseLane(f"http://127.0.0.1:{cls.api.server_port}",PUB,JWT)

    @classmethod
    def tearDownClass(cls):
        cls.api.shutdown(); cls.api.server_close()

    def test_status_never_returns_values(self):
        raw=json.dumps(self.lane.status())
        self.assertNotIn(PUB,raw)
        self.assertNotIn(JWT,raw)
        self.assertTrue(self.lane.status()["configured"])

    def test_mailbox_deposit(self):
        out=self.lane.deposit("thorkant",{"kind":"task","text":"ping"},"demo-1")
        self.assertEqual(out["rpc"],"mailbox_deposit")
        call=FakeSupabase.calls[-1]
        self.assertEqual(call["apikey"],PUB)
        self.assertEqual(call["authorization"],"Bearer "+JWT)

    def test_brain_search(self):
        out=self.lane.brain_search("federate","architecture",5)
        self.assertEqual(out["rpc"],"second_brain_search")
        self.assertEqual(out["echo"]["p_namespace"],"architecture")

if __name__=="__main__":
    unittest.main(verbosity=2)
