# Sister Stack Playground v0.2

Additive operator surface for the existing Lokivelli stack.

This does **not** replace Cross Seed Hub, OMEGA, Forge Control Plane, Supabase mailbox, second brain, or any agent runtime.

## Implemented

- responsive phone-first MCP Burger cockpit
- canonical browser envelope namespace: `lvx.sister-stack.v1`
- BroadcastChannel local fast lane
- `postMessage` bridge for embedded/local apps
- browser-local event log and browser-local receipt ledger
- workspace iframe dock
- live wterm + just-bash browser sandbox seat
- WebMCP registration on the wterm seat
- loopback Python bridge for the existing Forge Control Plane
- server-side Forge token injection for bounded actions only
- Supabase mailbox + second-brain server-side RPC adapter
- mailbox poll/deposit controls
- second-brain search/remember controls
- no browser credential fields and no committed runtime credentials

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

The envelope is the common handoff shape. It is **not** a new durable queue.

- browser/tab fast lane: BroadcastChannel
- embedded app bridge: postMessage
- local runtime handoff: loopback LVX bridge
- bounded execution: existing Forge Control Plane
- durable seat delivery: existing Supabase mailbox
- durable memory: existing Supabase second brain
- durable execution evidence: existing Forge/SHA/receipt systems

## wterm boundary

`playground/wterm.html` loads pinned `@wterm/dom@0.6.1` and `@wterm/just-bash@0.6.1` in the browser.

It is a **browser sandbox**, not the Termux host shell. Host PTY access remains a separate boundary.

The terminal registers into the playground through:

```js
window.LVX.registerTerminal("sister-stack-shell", {
  write(text) {},
  readText() {},
  sendText(text) {}
});
```

## Forge boundary

The browser does not receive `data/control_token`.

`bridge/server.py` talks to the existing Forge API on loopback and injects `X-Forge-Token` server-side only for the bounded Forge actions already supported by the control plane.

## Supabase boundary

The browser does not receive:

- `SUPABASE_PUBLISHABLE_KEY`
- `SUPABASE_ACCESS_TOKEN`
- any service-role credential

The bridge uses the existing authenticated-seat RPC contract. If an authenticated seat JWT is not configured, the mailbox/brain controls stay HOLD.

## Run on Termux / integrated mode

From the repo root:

```bash
bash bridge/run_termux.sh
```

Open:

```text
http://127.0.0.1:8765/playground/
```

The launcher discovers an existing `termux_forge_control_plane/data/control_token` under `$HOME` when available. It does not create, rotate, or print the token.

## Static preview only

```bash
python3 -m http.server 8765
```

The UI and browser sandbox terminal still load, but Forge/Supabase bridge controls correctly show HOLD.

## Status vocabulary

- `LIVE`: verified against the stated acceptance boundary
- `HOLD`: implementation exists but that acceptance boundary is not verified/configured
- `SOURCE`: existing source/build is available for wiring
- `EXTERNAL`: external component or adapter boundary, not automatically claimed installed

## Browser acceptance status

The wterm browser-sandbox boundary is verified by GitHub Actions with both the standalone terminal acceptance and parent playground/bridge integration jobs passing. This does not promote the Termux host PTY bridge or authenticated Supabase seat runtime; those remain HOLD.
