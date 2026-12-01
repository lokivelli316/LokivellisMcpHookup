const NS = "lvx.sister-stack.v1";
const RECEIPT_KEY = "lvx.sister-stack.receipts.v1";
const BUS_KEY = "lvx.sister-stack.bus.v1";
const subscribers = new Set();
const terminals = new Map();
let modules = [];
let channel = null;

const $ = (id) => document.getElementById(id);
const iso = () => new Date().toISOString();
const uid = () => crypto.randomUUID ? crypto.randomUUID() : `lvx-${Date.now()}-${Math.random().toString(16).slice(2)}`;

function safeParse(text, fallback = {}) {
  try { return JSON.parse(text); } catch { return fallback; }
}

function loadArray(key) {
  const v = safeParse(localStorage.getItem(key) || "[]", []);
  return Array.isArray(v) ? v : [];
}

function saveArray(key, value, max = 250) {
  localStorage.setItem(key, JSON.stringify(value.slice(-max)));
}

function makeEnvelope({source, target, kind, payload, correlation_id}) {
  return {
    namespace: NS,
    version: 1,
    event_id: uid(),
    correlation_id: correlation_id || uid(),
    created_at: iso(),
    source,
    target,
    kind,
    payload,
    transport: "browser-local"
  };
}

function addReceipt(envelope, state, detail = {}) {
  const receipts = loadArray(RECEIPT_KEY);
  receipts.push({
    receipt_id: uid(),
    event_id: envelope.event_id,
    correlation_id: envelope.correlation_id,
    state,
    at: iso(),
    detail
  });
  saveArray(RECEIPT_KEY, receipts);
  renderReceipts();
}

function appendBus(envelope, direction) {
  const bus = loadArray(BUS_KEY);
  bus.push({direction, at: iso(), envelope});
  saveArray(BUS_KEY, bus);
  renderBus();
}

function validateEnvelope(e) {
  return !!e && e.namespace === NS && e.version === 1 &&
    typeof e.event_id === "string" && typeof e.source === "string" &&
    typeof e.target === "string" && typeof e.kind === "string";
}

function ingest(envelope, transport = "local") {
  if (!validateEnvelope(envelope)) return false;
  appendBus(envelope, "IN");
  addReceipt(envelope, "observed", {transport});
  subscribers.forEach(fn => {
    try { fn(envelope); } catch (err) { console.error(err); }
  });
  for (const [name, adapter] of terminals) {
    try {
      if (typeof adapter.write === "function") {
        adapter.write(`[LVX] ${envelope.kind} ${envelope.source} -> ${envelope.target}\r\n`);
      }
    } catch (err) { console.warn("terminal adapter failed", name, err); }
  }
  return true;
}

function emit(input) {
  const envelope = validateEnvelope(input) ? input : makeEnvelope(input);
  appendBus(envelope, "OUT");
  addReceipt(envelope, "emitted", {transport:"browser-local"});
  if (channel) channel.postMessage(envelope);
  window.dispatchEvent(new CustomEvent("lvx-envelope", {detail: envelope}));
  if (window.LVX_NATIVE_BRIDGE && typeof window.LVX_NATIVE_BRIDGE.emit === "function") {
    try {
      window.LVX_NATIVE_BRIDGE.emit(envelope);
      addReceipt(envelope, "bridge_handoff", {bridge:"LVX_NATIVE_BRIDGE"});
    } catch (err) {
      addReceipt(envelope, "bridge_error", {message:String(err)});
    }
  }
  subscribers.forEach(fn => {
    try { fn(envelope); } catch (err) { console.error(err); }
  });
  return envelope;
}

function registerTerminal(name, adapter) {
  if (!name || !adapter || typeof adapter !== "object") throw new Error("name and adapter required");
  terminals.set(name, adapter);
  $("terminalMonitor").textContent += `\n[terminal] registered: ${name}`;
  return () => terminals.delete(name);
}

window.LVX = Object.freeze({
  namespace: NS,
  emit,
  subscribe(fn) { subscribers.add(fn); return () => subscribers.delete(fn); },
  registerTerminal,
  getModules() { return structuredClone(modules); }
});

if ("BroadcastChannel" in window) {
  channel = new BroadcastChannel(NS);
  channel.onmessage = (event) => ingest(event.data, "BroadcastChannel");
}

window.addEventListener("message", (event) => {
  const data = event.data;
  if (!data || data.namespace !== NS || !data.envelope) return;
  ingest(data.envelope, "postMessage");
});

function statusClass(status) {
  return ({LIVE:"live",HOLD:"hold",SOURCE:"source",EXTERNAL:"external"})[status] || "external";
}

function renderModules() {
  $("moduleGrid").innerHTML = modules.map(m => `
    <article class="module" id="module-${m.id}">
      <div class="row"><h3 style="flex:1">${m.name}</h3><span class="status ${statusClass(m.status)}">${m.status}</span></div>
      <p>${m.summary}</p>
      <div class="mono note">${m.boundary}</div>
    </article>`).join("");

  $("burgerLayers").innerHTML = modules.filter(m => m.layer).map(m => `
    <button class="layer" data-module="${m.id}">
      <span><strong>${m.layer}</strong> · ${m.name}</span>
      <span class="status ${statusClass(m.status)}">${m.status}</span>
    </button>`).join("");

  document.querySelectorAll("[data-module]").forEach(btn => btn.addEventListener("click", () => {
    activate("modules");
    document.getElementById("module-" + btn.dataset.module)?.scrollIntoView({behavior:"smooth", block:"center"});
  }));

  const counts = modules.reduce((a,m)=>(a[m.status]=(a[m.status]||0)+1,a),{});
  $("runtimeSummary").innerHTML = Object.entries(counts).map(([k,v]) =>
    `<span class="status ${statusClass(k)}" style="margin:3px">${k}: ${v}</span>`).join("");
}

function renderBus() {
  const bus = loadArray(BUS_KEY);
  $("busLog").textContent = bus.length ? bus.slice(-25).map(x =>
    `[${x.at}] ${x.direction} ${x.envelope.kind} :: ${x.envelope.source} -> ${x.envelope.target}\n${JSON.stringify(x.envelope.payload)}`
  ).join("\n\n") : "No envelopes yet.";
}

function renderReceipts() {
  const receipts = loadArray(RECEIPT_KEY);
  $("receiptLog").innerHTML = receipts.length ? receipts.slice().reverse().map(r => `
    <div class="receipt">
      <div class="row"><b>${r.state}</b><span class="mono note">${r.at}</span></div>
      <div class="mono">event ${r.event_id}</div>
      <div class="mono note">corr ${r.correlation_id}</div>
      <div class="note">${JSON.stringify(r.detail)}</div>
    </div>`).join("") : '<p class="note">No browser-local receipts yet.</p>';
}

function activate(name) {
  document.querySelectorAll("[data-view]").forEach(v => v.classList.toggle("active", v.dataset.view === name));
  document.querySelectorAll("[data-tab]").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
}

document.querySelectorAll("[data-tab]").forEach(btn => btn.addEventListener("click", () => activate(btn.dataset.tab)));

$("emit").addEventListener("click", () => {
  const payloadText = $("payload").value.trim() || "{}";
  const payload = safeParse(payloadText, null);
  if (payload === null) {
    $("busLog").textContent = "Payload is not valid JSON.";
    return;
  }
  emit({
    source: $("source").value.trim() || "operator",
    target: $("target").value.trim() || "playground",
    kind: $("kind").value,
    payload
  });
});

$("clearBus").addEventListener("click", () => { localStorage.removeItem(BUS_KEY); renderBus(); });
$("clearReceipts").addEventListener("click", () => { localStorage.removeItem(RECEIPT_KEY); renderReceipts(); });

$("loadWorkspace").addEventListener("click", () => {
  const url = $("workspaceUrl").value.trim();
  if (!url) return;
  $("workspaceFrame").src = url;
  emit({source:"operator", target:"workspace", kind:"workspace.load", payload:{url}});
});

$("detachWorkspace").addEventListener("click", () => {
  const url = $("workspaceUrl").value.trim();
  if (url) window.open(url, "_blank", "noopener,noreferrer");
});

fetch("./config.json", {cache:"no-store"})
  .then(r => { if (!r.ok) throw new Error(`config HTTP ${r.status}`); return r.json(); })
  .then(cfg => {
    modules = Array.isArray(cfg.modules) ? cfg.modules : [];
    renderModules();
    emit({source:"playground", target:"operator", kind:"module.status", payload:{modules:modules.length, loaded:true}});
  })
  .catch(err => {
    $("runtimeSummary").innerHTML = '<span class="status hold">HOLD</span> module registry failed to load';
    console.error(err);
  });

renderBus();
renderReceipts();
