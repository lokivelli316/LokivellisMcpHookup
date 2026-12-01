import { chromium } from "playwright";

const browser = await chromium.launch({headless:true});
const page = await browser.newPage({viewport:{width:1100,height:900}});
const errors = [];

page.on("pageerror", e => errors.push("pageerror: " + e.message));
page.on("console", m => {
  if (m.type() === "error") errors.push("console: " + m.text());
});

await page.goto("http://127.0.0.1:8765/playground/", {
  waitUntil:"networkidle",
  timeout:120000
});

await page.waitForFunction(
  () => window.LVX?.namespace === "lvx.sister-stack.v1",
  null,
  {timeout:30000}
);

await page.waitForFunction(
  () => window.LVX?.bridgeState?.().ready === true,
  null,
  {timeout:30000}
);

await page.waitForFunction(
  () => document.getElementById("forgeProjects")?.textContent?.includes("CI Demo"),
  null,
  {timeout:30000}
);

const frame = page.frames().find(f => f.url().endsWith("/playground/wterm.html"));
if (!frame) throw new Error("wterm iframe was not loaded");

await frame.waitForFunction(
  () => window.__WTERM_LIVE__?.ready === true,
  null,
  {timeout:120000}
);

await page.waitForFunction(
  () => document.getElementById("wtermStatus")?.textContent?.includes("LIVE BROWSER SANDBOX"),
  null,
  {timeout:30000}
);

const state = await page.evaluate(() => ({
  namespace: window.LVX.namespace,
  wterm: document.getElementById("wtermStatus")?.textContent,
  bridge: window.LVX.bridgeState(),
  supabase: document.getElementById("supabaseStatus")?.textContent,
  forge: document.getElementById("forgeMutationStatus")?.textContent,
  forgeProjects: document.getElementById("forgeProjects")?.textContent
}));

if (state.namespace !== "lvx.sister-stack.v1") {
  throw new Error("LVX namespace failed");
}
if (!state.bridge?.ready) {
  throw new Error("loopback bridge was not detected: " + JSON.stringify(state));
}
if (!String(state.wterm).includes("LIVE BROWSER SANDBOX")) {
  throw new Error("wterm parent registration failed: " + JSON.stringify(state));
}
if (!String(state.supabase).includes("HOLD")) {
  throw new Error("unconfigured Supabase lane did not remain HOLD: " + JSON.stringify(state));
}
if (!String(state.forge).includes("HOLD")) {
  throw new Error("unconfigured Forge mutation lane did not remain HOLD: " + JSON.stringify(state));
}
if (!String(state.forgeProjects).includes("CI Demo")) {
  throw new Error("Forge read lane did not populate: " + JSON.stringify(state));
}
if (errors.length) {
  throw new Error(errors.join("\n"));
}

console.log("PASS playground parent/wterm/bridge integration", JSON.stringify(state));
await browser.close();
