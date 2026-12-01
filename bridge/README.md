# LVX Sister Stack Loopback Bridge

This bridge serves the repository and connects the browser playground to the existing Termux Forge Control Plane and Supabase mailbox/second-brain lanes without putting runtime credentials in browser JavaScript.

## Run

Read-only Forge discovery works without a Forge mutation token:

```bash
python3 bridge/server.py
```

For bounded Forge mutations, provide the existing Forge token only to the server process:

```bash
export FORGE_TOKEN_FILE='/path/to/termux_forge_control_plane/data/control_token'
python3 bridge/server.py
```

For the Supabase seat lane, provide the existing public project values and an authenticated seat JWT only to the server process:

```bash
export SUPABASE_URL='https://YOUR_PROJECT.supabase.co'
export SUPABASE_PUBLISHABLE_KEY='YOUR_PUBLISHABLE_KEY'
export SUPABASE_ACCESS_TOKEN='AUTHENTICATED_SEAT_JWT'
python3 bridge/server.py
```

Then open:

```text
http://127.0.0.1:8765/playground/
```

The bridge refuses non-loopback binds.

## Browser-facing bridge routes

Read/status:

- `GET /bridge/status`
- `GET /bridge/forge/status`
- `GET /bridge/forge/projects`
- `GET /bridge/forge/projects/<id>/health`
- `GET /bridge/supabase/status`
- `GET /bridge/receipts`

Bounded writes/RPCs:

- `POST /bridge/lvx/envelope`
- `POST /bridge/forge/projects/<id>/<action>`
- `POST /bridge/mailbox/poll`
- `POST /bridge/mailbox/deposit`
- `POST /bridge/brain/search`
- `POST /bridge/brain/remember`

## Boundaries

- Forge remains the DEVICE / JOB / EXECUTE authority.
- The bridge does not execute arbitrary shell text.
- Allowed Forge mutations are: state, start, stop, tunnel/start, tunnel/stop, open.
- The Forge token is injected server-side only.
- Forge `/api/status` currently returns its control token. The bridge explicitly strips that field before returning status to the browser.
- Supabase URL/key/JWT values are never returned by `/bridge/status`; status exposes configured/not-configured booleans only.
- Supabase uses an authenticated seat JWT, not a service-role key.
- LVX envelopes are recorded in an additive JSONL receipt ledger under `bridge/data/receipts.jsonl`.
- Supabase remains the durable mailbox/second-brain lane. Browser localStorage receipts remain local UI evidence only.
- If authenticated seat credentials do not exist, the Supabase lane stays HOLD.
