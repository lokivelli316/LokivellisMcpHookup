const NS = "lvx.sister-stack.v1";
const RECEIPT_KEY = "lvx.sister-stack.receipts.v1";
const BUS_KEY = "lvx.sister-stack.bus.v1";
const subscribers = new Set();
const terminals = new Map();
const bridgePromises = new Map();
let modules = [];
let channel = null;
let bridgeState = {ready:false, mutations:false, supabaseConfigured:false};

const $ = (id) => document.getElementById(id);
const iso = () => new Date().toISOString();
const uid = () => crypto.randomUUID ? crypto.randomUUID() : `lvx-${Date.now()}-${Math.random().toString(16).slice(2)}`;
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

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
    payload: payload || {},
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
    typeof e.event_id === "string" && typeof e.correlation_id === "string" &&
    typeof e.source === "string" && typeof e.target === "string" &&
    typeof e.kind === "string" && (!e.payload || typeof e.payload === "object");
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
    } catch (err) {
      console.warn("terminal adapter failed", name, err);
    }
  }
  return true;
}

function handoffToNativeBridge(envelope) {
  if (!window.LVX_NATIVE_BRIDGE || typeof window.LVX_NATIVE_BRIDGE.emit !== "function") return null;
  try {
    const promise = Promise.resolve(window.LVX_NATIVE_BRIDGE.emit(envelope))
      .then(result => {
        addReceipt(envelope, "bridge_handoff", {bridge:"LVX_NATIVE_BRIDGE", ok:true});
        return result;
      })
      .catch(err => {
        addReceipt(envelope, "bridge_error", {bridge:"LVX_NATIVE_BRIDGE", message:String(err)});
        throw err;
      })
      .finally(() => bridgePromises.delete(envelope.event_id));
    bridgePromises.set(envelope.event_id, promise);
    return promise;
  } catch (err) {
    addReceipt(envelope, "bridge_error", {bridge:"LVX_NATIVE_BRIDGE", message:String(err)});
    return null;
  }
}

function emit(input) {
  const envelope = validateEnvelope(input) ? input : makeEnvelope(input);
  appendBus(envelope, "OUT");
  addReceipt(envelope, "emitted", {transport:"browser-local"});
  if (channel) channel.postMessage(envelope);
  window.dispatchEvent(new CustomEvent("lvx-envelope", {detail: envelope}));
  // Callers that care await bridgePromises; this extra catch only stops a failed
  // handoff from surfacing as an unhandled rejection (the bridge_error receipt is kept).
  handoffToNativeBridge(envelope)?.catch(() => {});
  subscribers.forEach(fn => {
    try { fn(envelope); } catch (err) { console.error(err); }
  });
  return envelope;
}

function registerTerminal(name, adapter) {
  if (!name || !adapter || typeof adapter !== "object") throw new Error("name and adapter required");
  terminals.set(name, adapter);
  if ($("terminalMonitor")) $("terminalMonitor").textContent += `\n[terminal] registered: ${name}`;
  return () => terminals.delete(name);
}

window.LVX = Object.freeze({
  namespace: NS,
  emit,
  subscribe(fn) { subscribers.add(fn); return () => subscribers.delete(fn); },
  registerTerminal,
  getModules() { return structuredClone(modules); },
  bridgeState() { return {...bridgeState}; }
});

if ("BroadcastChannel" in window) {
  channel = new BroadcastChannel(NS);
  channel.onmessage = (event) => ingest(event.data, "BroadcastChannel");
}

// Only this playground's own origin may post envelopes onto the bus. A foreign page
// that frames or opens the playground is refused and the refusal is receipted.
window.addEventListener("message", (event) => {
  const data = event.data;
  if (!data || data.namespace !== NS || !data.envelope) return;
  if (event.origin !== location.origin) {
    const e = validateEnvelope(data.envelope) ? data.envelope : makeEnvelope({source:"unknown", target:"bus", kind:"refused"});
    addReceipt(e, "refused_foreign_origin", {transport:"postMessage", origin:String(event.origin).slice(0, 200)});
    return;
  }
  ingest(data.envelope, "postMessage");
});

function statusClass(status) {
  return ({LIVE:"live",HOLD:"hold",SOURCE:"source",EXTERNAL:"external"})[status] || "external";
}

function renderModules() {
  $("moduleGrid").innerHTML = modules.map(m => `
    <article class="module" id="module-${esc(m.id)}">
      <div class="row"><h3 style="flex:1">${esc(m.name)}</h3><span class="status ${statusClass(m.status)}">${esc(m.status)}</span></div>
      <p>${esc(m.summary)}</p>
      <div class="mono note">${esc(m.boundary)}</div>
    </article>`).join("");

  $("burgerLayers").innerHTML = modules.filter(m => m.layer).map(m => `
    <button class="layer" data-module="${esc(m.id)}">
      <span><strong>${esc(m.layer)}</strong> · ${esc(m.name)}</span>
      <span class="status ${statusClass(m.status)}">${esc(m.status)}</span>
    </button>`).join("");

  document.querySelectorAll("[data-module]").forEach(btn => btn.addEventListener("click", () => {
    activate("modules");
    document.getElementById("module-" + btn.dataset.module)?.scrollIntoView({behavior:"smooth", block:"center"});
  }));

  const counts = modules.reduce((a,m)=>(a[m.status]=(a[m.status]||0)+1,a),{});
  $("runtimeSummary").innerHTML = Object.entries(counts).map(([k,v]) =>
    `<span class="status ${statusClass(k)}" style="margin:3px">${esc(k)}: ${v}</span>`).join("");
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
      <div class="row"><b>${esc(r.state)}</b><span class="mono note">${esc(r.at)}</span></div>
      <div class="mono">event ${esc(r.event_id)}</div>
      <div class="mono note">corr ${esc(r.correlation_id)}</div>
      <div class="note">${esc(JSON.stringify(r.detail))}</div>
    </div>`).join("") : '<p class="note">No browser-local receipts yet.</p>';
}

function activate(name) {
  document.querySelectorAll("[data-view]").forEach(v => v.classList.toggle("active", v.dataset.view === name));
  document.querySelectorAll("[data-tab]").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
}

async function bridgePost(path, body) {
  const resp = await fetch(path, {
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify(body || {})
  });
  const value = await resp.json().catch(() => ({}));
  if (!resp.ok || value.ok === false) throw new Error(value.error || `bridge HTTP ${resp.status}`);
  return value;
}

function setSupabaseControls(configured) {
  document.querySelectorAll(".supabase-action").forEach(btn => { btn.disabled = !configured; });
  const el = $("supabaseStatus");
  if (!el) return;
  el.className = "status " + (configured ? "live" : "hold");
  el.textContent = configured ? "SEAT LANE CONFIGURED" : "SEAT LANE HOLD";
}

async function setupNativeBridge() {
  const el = $("nativeBridgeStatus");
  try {
    const resp = await fetch("/bridge/status", {cache:"no-store"});
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    if (!data.ok || data.namespace !== NS) throw new Error("unexpected bridge response");

    bridgeState = {
      ready: true,
      mutations: data.forge_mutations_configured === true,
      forge: data.forge_status || null,
      forge_error: data.forge_error || null,
      supabaseConfigured: data.supabase?.configured === true,
      supabase: data.supabase || null
    };

    window.LVX_NATIVE_BRIDGE = Object.freeze({
      async emit(envelope) {
        return bridgePost("/bridge/lvx/envelope", envelope);
      }
    });

    if (el) {
      el.innerHTML = `<span class="status live">LIVE</span> loopback bridge · Forge mutations ${bridgeState.mutations ? '<b style="color:var(--green)">CONFIGURED</b>' : '<b class="warn">HOLD</b>'} · Supabase ${bridgeState.supabaseConfigured ? '<b style="color:var(--green)">CONFIGURED</b>' : '<b class="warn">HOLD</b>'}`;
    }
    if ($("forgeMutationStatus")) {
      $("forgeMutationStatus").className = "status " + (bridgeState.mutations ? "live" : "hold");
      $("forgeMutationStatus").textContent = bridgeState.mutations ? "MUTATIONS CONFIGURED" : "MUTATIONS HOLD";
    }
    setSupabaseControls(bridgeState.supabaseConfigured);
    await loadForgeProjects();
  } catch (err) {
    bridgeState = {ready:false, mutations:false, supabaseConfigured:false, error:String(err)};
    setSupabaseControls(false);
    if (el) el.innerHTML = '<span class="status hold">HOLD</span> loopback bridge not detected; run <span class="mono">python3 bridge/server.py</span>';
  }
}

async function loadForgeProjects() {
  const target = $("forgeProjects");
  if (!target) return;
  if (!bridgeState.ready) {
    target.innerHTML = '<p class="note">Loopback bridge not connected.</p>';
    return;
  }
  try {
    const resp = await fetch("/bridge/forge/projects", {cache:"no-store"});
    const data = await resp.json();
    if (!resp.ok || !data.ok || !Array.isArray(data.projects)) throw new Error(data.error || `HTTP ${resp.status}`);
    if (!data.projects.length) {
      target.innerHTML = '<p class="note">Forge registry is reachable and currently empty.</p>';
      return;
    }

    target.innerHTML = data.projects.map(p => {
      const state = esc(p.state || "UNKNOWN");
      const status = state === "LIVE" ? "live" : state === "DISABLED" ? "hold" : "source";
      const process = p.process?.running ? "RUNNING" : (p.process?.owned ? "STOPPED" : "UNOWNED");
      return `<article class="module">
        <div class="row"><h3 style="flex:1">${esc(p.name || p.id)}</h3><span class="status ${status}">${state}</span></div>
        <p class="mono">${esc(p.id)} · ${esc(p.profile || "")} · port ${esc(p.port || "—")}</p>
        <div class="note">process: ${esc(process)} · listener: ${p.port_listening ? "yes" : "no"}</div>
        <div class="row" style="margin-top:9px">
          <button class="btn forge-action" data-project="${esc(p.id)}" data-action="start" ${bridgeState.mutations ? "" : "disabled"}>Start</button>
          <button class="btn forge-action" data-project="${esc(p.id)}" data-action="stop" ${bridgeState.mutations ? "" : "disabled"}>Stop</button>
          <button class="btn forge-health" data-project="${esc(p.id)}">Health</button>
        </div>
        <pre class="forge-health-out" data-health-for="${esc(p.id)}" style="display:none"></pre>
      </article>`;
    }).join("");

    document.querySelectorAll(".forge-action").forEach(btn => btn.addEventListener("click", async () => {
      btn.disabled = true;
      try {
        const envelope = emit({
          source:"operator",
          target:"forge-control-plane",
          kind:"forge.action",
          payload:{project_id:btn.dataset.project, action:btn.dataset.action, body:{}}
        });
        const pending = bridgePromises.get(envelope.event_id);
        if (pending) await pending;
        await loadForgeProjects();
      } catch (err) {
        alert("Forge action HOLD: " + String(err));
      } finally {
        btn.disabled = !bridgeState.mutations;
      }
    }));

    document.querySelectorAll(".forge-health").forEach(btn => btn.addEventListener("click", async () => {
      const out = document.querySelector(`[data-health-for="${CSS.escape(btn.dataset.project)}"]`);
      if (out) { out.style.display = "block"; out.textContent = "checking…"; }
      try {
        const r = await fetch(`/bridge/forge/projects/${encodeURIComponent(btn.dataset.project)}/health`, {cache:"no-store"});
        const d = await r.json();
        if (out) out.textContent = JSON.stringify(d.health || d, null, 2);
      } catch (err) {
        if (out) out.textContent = String(err);
      }
    }));
  } catch (err) {
    target.innerHTML = `<p class="warn">Forge inventory HOLD: ${esc(err)}</p>`;
  }
}

async function mailboxPoll() {
  const out = $("mailboxPollOut");
  out.textContent = "polling…";
  try {
    const value = await bridgePost("/bridge/mailbox/poll", {limit:20});
    out.textContent = JSON.stringify(value.result, null, 2);
  } catch (err) {
    out.textContent = "HOLD: " + String(err);
  }
}

async function mailboxDeposit() {
  const out = $("mailDepositOut");
  const payload = safeParse($("mailPayload").value.trim() || "{}", null);
  if (payload === null) {
    out.textContent = "Payload JSON is invalid.";
    return;
  }
  payload.kind = $("mailKind").value.trim() || payload.kind || "message";
  const dedup = $("mailDedup").value.trim();
  if (!dedup) {
    out.textContent = "Dedup key is required.";
    return;
  }
  out.textContent = "depositing…";
  try {
    const envelope = emit({
      source:"operator",
      target:"supabase-mailbox",
      kind:"mailbox.deposit",
      payload:{
        recipient_id:$("mailRecipient").value.trim(),
        payload,
        dedup_key:dedup
      }
    });
    const pending = bridgePromises.get(envelope.event_id);
    if (!pending) {
      out.textContent = `HOLD: no bridge is connected, so nothing was stored.\nStart the loopback bridge and reload. (event ${envelope.event_id} stayed on the local bus only)`;
      return;
    }
    const value = await pending;
    out.textContent = JSON.stringify(value?.result ?? value, null, 2);
  } catch (err) {
    out.textContent = "HOLD: " + String(err);
  }
}

async function brainSearch() {
  const out = $("brainSearchOut");
  out.textContent = "searching…";
  try {
    const value = await bridgePost("/bridge/brain/search", {
      query:$("brainQuery").value.trim(),
      namespace:$("brainNamespace").value.trim() || null,
      limit:20
    });
    out.textContent = JSON.stringify(value.result, null, 2);
  } catch (err) {
    out.textContent = "HOLD: " + String(err);
  }
}

async function brainRemember() {
  const out = $("brainRememberOut");
  const content = $("brainContent").value.trim();
  if (!content) {
    out.textContent = "Content is required.";
    return;
  }
  const tags = $("brainTags").value.split(",").map(x => x.trim()).filter(Boolean);
  out.textContent = "remembering…";
  try {
    const envelope = emit({
      source:"operator",
      target:"second-brain",
      kind:"brain.remember",
      payload:{
        content,
        title:$("brainTitle").value.trim() || null,
        namespace:$("brainRememberNamespace").value.trim() || "global",
        memory_kind:"note",
        tags,
        metadata:{source:"sister-stack-playground"},
        visibility:$("brainVisibility").value
      }
    });
    const pending = bridgePromises.get(envelope.event_id);
    const value = pending ? await pending : null;
    out.textContent = JSON.stringify(value?.result ?? value ?? {event_id:envelope.event_id}, null, 2);
  } catch (err) {
    out.textContent = "HOLD: " + String(err);
  }
}

subscribers.add((envelope) => {
  if (envelope.kind === "terminal.status" && envelope.payload?.ready === true) {
    const status = $("wtermStatus");
    if (status) {
      status.className = "status live";
      status.textContent = "LIVE BROWSER SANDBOX";
    }
  }
});

document.querySelectorAll("[data-tab]").forEach(btn => btn.addEventListener("click", () => activate(btn.dataset.tab)));

$("emit").addEventListener("click", () => {
  const payloadText = $("payload").value.trim() || "{}";
  const payload = safeParse(payloadText, null);
  if (payload === null) {
    $("busLog").textContent = "Payload is not valid JSON.";
    return;
  }
  emit({
    source:$("source").value.trim() || "operator",
    target:$("target").value.trim() || "playground",
    kind:$("kind").value,
    payload
  });
});

$("clearBus").addEventListener("click", () => { localStorage.removeItem(BUS_KEY); renderBus(); });
$("clearReceipts").addEventListener("click", () => { localStorage.removeItem(RECEIPT_KEY); renderReceipts(); });
$("refreshForge")?.addEventListener("click", loadForgeProjects);
$("mailboxPoll")?.addEventListener("click", mailboxPoll);
$("mailDeposit")?.addEventListener("click", mailboxDeposit);
$("brainSearch")?.addEventListener("click", brainSearch);
$("brainRemember")?.addEventListener("click", brainRemember);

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
setSupabaseControls(false);
setupNativeBridge();
