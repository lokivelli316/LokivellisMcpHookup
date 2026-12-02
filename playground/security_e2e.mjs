// Browser security acceptance: a page on another origin must not be able to
// (1) post envelopes onto the playground bus, or (2) drive the loopback bridge.
// Needs the bridge running: python3 bridge/server.py   (port 8765)
import http from "node:http";
import { chromium } from "playwright";

const NS = "lvx.sister-stack.v1";
const PLAYGROUND = "http://127.0.0.1:8765/playground/index.html";
const EVIL_PORT = 8799;

// A "foreign site": different origin (localhost:8799 vs 127.0.0.1:8765).
const evil = http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/html" });
  res.end(`<!doctype html><iframe id="f" src="${PLAYGROUND}" width="400" height="300"></iframe>
<script>
window.__bridgeAttempt = fetch("http://127.0.0.1:8765/bridge/forge/projects/demo/tunnel/start",
  {method:"POST", mode:"no-cors", headers:{"Content-Type":"text/plain"}, body:"{}"}).then(()=>"sent", e=>"blocked:"+e);
document.getElementById("f").onload = () => setTimeout(() => {
  const e = {namespace:"${NS}", version:1, event_id:"evil-1", correlation_id:"evil-1", source:"evil", target:"forge", kind:"forge.action", payload:{action:"tunnel/start"}};
  document.getElementById("f").contentWindow.postMessage({namespace:"${NS}", envelope:e}, "*");
  window.__posted = true;
}, 800);
</script>`);
});
await new Promise((r) => evil.listen(EVIL_PORT, "127.0.0.1", r));

const browser = await chromium.launch({ args: ["--no-sandbox"] });
let failed = false;
const check = (name, ok, detail = "") => { console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`); if (!ok) failed = true; };
try {
  const page = await browser.newPage();
  await page.goto(`http://localhost:${EVIL_PORT}/`);
  await page.waitForFunction(() => window.__posted === true, null, { timeout: 30000 });
  await page.waitForTimeout(800);
  const frame = page.frames().find((f) => f.url().startsWith(PLAYGROUND));
  const seen = await frame.evaluate(() => ({
    bus: JSON.parse(localStorage.getItem("lvx.sister-stack.bus.v1") || "[]").map((b) => b.envelope?.event_id),
    receipts: JSON.parse(localStorage.getItem("lvx.sister-stack.receipts.v1") || "[]").map((r) => r.state),
  }));
  check("foreign postMessage did not reach the bus", !seen.bus.includes("evil-1"));
  check("foreign postMessage was refused with a receipt", seen.receipts.includes("refused_foreign_origin"));

  const own = await browser.newPage();
  await own.goto(PLAYGROUND);
  await own.waitForTimeout(500);
  await own.evaluate((ns) => window.postMessage({ namespace: ns, envelope: { namespace: ns, version: 1, event_id: "own-1", correlation_id: "own-1", source: "operator", target: "bus", kind: "test", payload: {} } }, location.origin), NS);
  await own.waitForTimeout(300);
  const ownBus = await own.evaluate(() => JSON.parse(localStorage.getItem("lvx.sister-stack.bus.v1") || "[]").map((b) => b.envelope?.event_id));
  check("same-origin postMessage still reaches the bus", ownBus.includes("own-1"));

  const r = await fetch("http://127.0.0.1:8765/bridge/forge/projects/demo/tunnel/start",
    { method: "POST", headers: { "Content-Type": "text/plain", Origin: `http://localhost:${EVIL_PORT}` }, body: "{}" });
  check("bridge refuses the foreign page's request", r.status === 403 || r.status === 415, `HTTP ${r.status}`);
} finally {
  await browser.close();
  evil.close();
}
if (failed) process.exit(1);
console.log("PASS playground security acceptance");
