// Vendored, no CDN at runtime: @wterm/dom@0.6.1 + @wterm/just-bash@0.6.1 + just-bash@3.6.0
// bundled into ./vendor/wterm-bundle.js (see vendor/README.md for how to rebuild and verify).
import { WTerm, BashShell } from "./vendor/wterm-bundle.js";

const status = document.getElementById("status");
const host = document.getElementById("terminal");
const setStatus = (text, cls) => {
  status.textContent = text;
  status.className = "pill " + cls;
};

let term;
let shell;
let unregister = null;

function parentLVX() {
  try {
    if (window.parent !== window && window.parent.LVX) return window.parent.LVX;
  } catch {}
  return window.LVX || null;
}

function emit(kind, payload = {}) {
  const lvx = parentLVX();
  if (!lvx?.emit) return null;
  return lvx.emit({
    source: "wterm:sister-stack-shell",
    target: "playground",
    kind,
    payload
  });
}

async function boot() {
  setStatus("INITIALIZING", "loading");

  term = new WTerm(host, {
    autoResize: true,
    cursorBlink: true,
    scrollbackLines: 3000,
    webmcp: {
      name: "sister-stack-shell",
      description: "Lokivelli Sister Stack browser sandbox terminal"
    },
    onData: (data) => shell?.handleInput(data)
  });
  await term.init();

  shell = new BashShell({
    greeting: [
      "\x1b[1;32mLOKIVELLI SISTER STACK PLAYGROUND\x1b[0m",
      "\x1b[38;5;208mMCP BURGER wterm seat online\x1b[0m",
      "Browser sandbox only. Termux/host PTY remains a separate bridge.",
      "Try: help | ls | pwd | echo MCP BURGER | sha256sum /home/user/README.md"
    ],
    files: {
      "/home/user/README.md":
        "# Sister Stack wterm Seat\n\n" +
        "This is an in-browser sandbox terminal attached to the LVX envelope surface.\n" +
        "It is not the host shell and contains no operator credentials.\n",
      "/home/user/STACK.json": JSON.stringify({
        namespace: "lvx.sister-stack.v1",
        seat: "sister-stack-shell",
        transport: "browser-sandbox",
        durable_transport: "Supabase mailbox (separate runtime lane)"
      }, null, 2) + "\n"
    },
    env: {
      SHELL: "/bin/bash",
      TERM: "xterm-256color",
      LVX_NAMESPACE: "lvx.sister-stack.v1",
      LVX_SEAT: "sister-stack-shell"
    }
  });
  await shell.attach((data) => term.write(data));

  const lvx = parentLVX();
  if (lvx?.registerTerminal) {
    unregister = lvx.registerTerminal("sister-stack-shell", {
      write: (text) => term.write(text),
      readText: () => term.readText(),
      sendText: (text) => shell.handleInput(text)
    });
  }

  window.addEventListener("beforeunload", () => unregister?.(), {once:true});
  setStatus("LIVE SANDBOX", "live");
  emit("terminal.status", {ready:true, mode:"browser-sandbox", webmcp:true});

  window.__WTERM_LIVE__ = {
    ready: true,
    mode: "browser-sandbox",
    version: "0.6.1",
    async type(text) { await shell.handleInput(text); },
    async readText() { return await term.readText(); },
    cwd() { return shell.cwd; }
  };
}

document.getElementById("clear").addEventListener("click", () => {
  term?.write("\x1b[2J\x1b[H");
});

document.getElementById("demo").addEventListener("click", () => {
  const e = emit("operator.note", {text:"MCP Burger terminal says hello"});
  term?.write(e
    ? "\r\n\x1b[1;32m[LVX] envelope emitted to playground\x1b[0m\r\n"
    : "\r\n\x1b[33m[LVX] parent playground bridge not present in standalone mode\x1b[0m\r\n");
});

boot().catch((err) => {
  console.error(err);
  setStatus("HOLD", "bad");
  host.textContent = "wterm failed to initialize: " + (err?.message || String(err));
  window.__WTERM_LIVE__ = {ready:false,error:String(err)};
});
