# Sister Stack Playground v0.1

Additive operator surface for the existing Lokivelli stack.

This does **not** replace Cross Seed Hub, OMEGA, Forge Control Plane, Supabase mailbox, second brain, or any agent runtime.

## What is implemented on this branch

- responsive phone-first playground UI
- MCP Burger stack view
- evidence-based module status registry
- canonical browser envelope namespace: `lvx.sister-stack.v1`
- BroadcastChannel local fast lane
- `postMessage` bridge for embedded/local apps
- browser-local event log and browser-local receipt ledger
- workspace iframe dock
- native bridge hook: `window.LVX_NATIVE_BRIDGE.emit(envelope)`
- terminal adapter hook: `window.LVX.registerTerminal(name, adapter)`
- no browser credential fields and no committed secrets

## Envelope v1

```json
{
  "namespace": "lvx.sister-stack.v1",
  "version": 1,
  "event_id": "uuid",
  "correlation_id": "uuid",
  "created_at": "ISO-8601",
  "source": "operator",
  "target": "playground",
  "kind": "job.request",
  "payload": {},
  "transport": "browser-local"
}
```

The browser envelope is the common handoff shape. It is **not** a new durable queue.

- browser/tab fast lane: BroadcastChannel
- embedded app bridge: postMessage
- local runtime handoff: LVX_NATIVE_BRIDGE
- durable seat delivery: existing Supabase mailbox
- durable execution evidence: existing Forge/SHA/receipt systems

## wterm boundary

wterm is intentionally not vendored in v0.1. The playground exposes an adapter seat:

```js
const unregister = window.LVX.registerTerminal("vesper", {
  write(text) {
    terminal.write(text);
  }
});
```

A later package/build step can import `@wterm/dom` or `@wterm/react` without changing the envelope contract.

## Status vocabulary

- `LIVE`: verified live path already evidenced
- `HOLD`: part exists but the stated acceptance boundary is not yet verified
- `SOURCE`: existing source/build is available for wiring
- `EXTERNAL`: candidate external component, not claimed installed or connected

## Run locally

From the repo root:

```bash
python3 -m http.server 8765
```

Open:

```text
http://127.0.0.1:8765/playground/
```

No key is needed to load the playground.
