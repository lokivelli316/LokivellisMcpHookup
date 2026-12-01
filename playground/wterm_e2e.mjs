import { chromium } from "playwright";

const browser = await chromium.launch({headless:true});
const page = await browser.newPage({viewport:{width:1000,height:800}});
const errors = [];
page.on("pageerror", e => errors.push("pageerror: " + e.message));
page.on("console", m => { if (m.type() === "error") errors.push("console: " + m.text()); });

await page.goto("http://127.0.0.1:8765/playground/wterm.html", {waitUntil:"networkidle", timeout:120000});
await page.waitForFunction(() => window.__WTERM_LIVE__?.ready === true, null, {timeout:120000});
await page.evaluate(async () => {
  await window.__WTERM_LIVE__.type("echo WTERM_LVX_OK\r");
});
await page.waitForFunction(async () => (await window.__WTERM_LIVE__.readText()).includes("WTERM_LVX_OK"), null, {timeout:30000});
const state = await page.evaluate(async () => ({
  ready: window.__WTERM_LIVE__.ready,
  mode: window.__WTERM_LIVE__.mode,
  cwd: window.__WTERM_LIVE__.cwd(),
  text: (await window.__WTERM_LIVE__.readText()).slice(-800)
}));
if (!state.ready || state.mode !== "browser-sandbox" || !state.text.includes("WTERM_LVX_OK")) {
  throw new Error("wterm integration acceptance failed: " + JSON.stringify(state));
}
if (errors.length) throw new Error(errors.join("\n"));
console.log("PASS wterm browser integration", JSON.stringify({ready:state.ready,mode:state.mode,cwd:state.cwd}));
await browser.close();
