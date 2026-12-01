# LVX Sister Stack Loopback Bridge

This bridge serves the repository and connects the browser playground to the existing Termux Forge Control Plane without moving the Forge control token into browser JavaScript.

## Run

Read-only Forge discovery works without a token:

```bash
python3 bridge/server.py
```

For bounded Forge mutations, provide the existing Forge token only to the server process:

```bash
export FORGE_TOKEN_FILE='/path/to/termux_forge_control_plane/data/control_token'
python3 bridge/server.py
```

Then open:

```text
http://127.0.0.1:8765/playground/
```

The bridge refuses non-loopback binds.

## Boundaries

- Forge remains the DEVICE / JOB / EXECUTE authority.
- The bridge does not execute arbitrary shell text.
- Allowed Forge mutations are: state, start, stop, tunnel/start, tunnel/stop, open.
- The Forge token is injected server-side only.
- Forge `/api/status` currently returns its control token. The bridge explicitly strips that field before returning status to the browser.
- LVX envelopes are recorded in an additive JSONL receipt ledger under `bridge/data/receipts.jsonl`.
- Supabase durable mailbox/second-brain operations remain a separate lane.
