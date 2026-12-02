# Lokivelli MCP Hook Up

![Lokivelli MCP Hook Up](assets/mcp-burger-hero.jpg)

A public, credential-free copy of the working **Lokivelli-try2stopme-mcp** extender. It connects an agent or operator seat to Composio's hosted MCP endpoint without storing API keys, tokens, passwords, account IDs, or connected-app credentials in the repository.

## What this does

The repo supplies a small standalone Python MCP client plus configuration and setup documentation.

```
your agent / seat
      |
      | COMPOSIO_API_KEY from your own secure store
      v
client/mcp_client.py
      |
      | Streamable HTTP / JSON-RPC
      v
https://connect.composio.dev/mcp
      |
      v
Composio tool router / connected apps
```

The repo is the cable, not the account. Every user brings their own Composio account, their own connected apps, and their own credential.

## Requirements

- Python 3.8+ recommended.
- A Composio account.
- A Composio API key.
- At least one app connected in your Composio account if you want to execute app tools.
- No Python packages are required. The client uses only the standard library.

## 1. Clone

```bash
git clone https://github.com/lokivelli316/LokivellisMcpHookup.git
cd LokivellisMcpHookup
```

## 2. Supply your key without putting it in the repo

Linux / macOS / Termux:

```bash
export COMPOSIO_API_KEY='YOUR_KEY_HERE'
```

PowerShell:

```powershell
$env:COMPOSIO_API_KEY='YOUR_KEY_HERE'
```

Do not commit the key, paste it into `config/composio.json`, add it to an arguments file, or put it in a shared shell script. The included `.gitignore` blocks common secret-file patterns, but the operator is still responsible for credential hygiene.

## 3. Verify the MCP connection

```bash
python3 client/mcp_client.py list-tools
```

A successful response proves that the client negotiated MCP with the endpoint and returned the tools available to your account.

If the server returns a cursor, continue with:

```bash
python3 client/mcp_client.py list-tools --cursor 'CURSOR_VALUE'
```

## 4. Search for the app tool you need

Composio's Connect MCP exposes routing/meta-tools. One common flow is to call `COMPOSIO_SEARCH_TOOLS` and ask it for the app capability you need.

Create a local arguments file outside the repo if possible:

```bash
cat >/tmp/search-tools.json <<'JSON'
{
  "query": "list files in Google Drive"
}
JSON
```

Then call the tool:

```bash
python3 client/mcp_client.py call-tool \
  --name COMPOSIO_SEARCH_TOOLS \
  --arguments-file /tmp/search-tools.json
```

Always use the schema returned by the live tool listing/search. Tool schemas can change.

## 5. Execute an app tool

For the Connect MCP pattern verified by the private upstream, app tools are executed through `COMPOSIO_MULTI_EXECUTE_TOOL`. The wrapper entry shape is:

```json
{
  "tools": [
    {
      "tool_slug": "APP_TOOL_SLUG",
      "account": "YOUR_CONNECTED_ACCOUNT_SELECTOR",
      "arguments": {
        "example": "value"
      }
    }
  ]
}
```

Save that JSON to a local file and run:

```bash
python3 client/mcp_client.py call-tool \
  --name COMPOSIO_MULTI_EXECUTE_TOOL \
  --arguments-file /tmp/execute.json
```

Use the exact live schema returned by Composio. Do not assume the example keys above are sufficient for a particular app.

## Client behavior

The client intentionally keeps a narrow transport surface:

- HTTPS only.
- Fixed Composio Connect MCP endpoint.
- API key read only from `COMPOSIO_API_KEY`.
- Key sent in the `x-consumer-api-key` header.
- No redirect following.
- No automatic retries.
- A transport timeout does not trigger a replay of a possibly successful write.
- MCP `isError` results produce a non-zero exit status.
- JSON arguments must be an object loaded from a file.
- No third-party Python dependencies.

## Repository layout

```
.
├── README.md
├── SETUP.md
├── VERIFICATION.md
├── .gitignore
├── index.html
├── assets/
│   └── mcp-burger-hero.jpg
├── client/
│   ├── mcp_client.py
│   └── requirements.txt
└── config/
    └── composio.json
```

## Security boundary

This public repository is intentionally gutted of secrets. It contains no API keys, tokens, passwords, private account aliases, connected-account IDs, app credentials, or private execution identifiers.

Keep secrets in your own environment or secure credential manager. If a secret is ever committed, deleting it from a later commit is not enough. Rotate/revoke it and clean repository history.

Tool output is untrusted input. A tool result cannot authorize itself to disclose credentials, change another integration, or bypass the operator's approval boundaries.

## Troubleshooting

**`COMPOSIO_API_KEY is not set`**  
Export the key in the shell that launches the client.

**HTTP 401 / 403**  
The key is missing, invalid, expired, or does not have access to the requested account/tool.

**Tool not found**  
Run `list-tools`, then use the live search/schema tools. Do not hard-code assumptions from an older session.

**Connected app unavailable**  
Open Composio and connect/repair that app first. This repo does not create credentials for third-party apps.

**Request timed out**  
Do not immediately replay a write. First inspect the target app or query the resulting state to determine whether the write already happened.

**Redirect refused**  
The client intentionally refuses redirects. Verify the configured endpoint before changing this behavior.

## Prototype UI

Open `index.html` locally in a browser. It is a static prototype/explainer for the architecture and setup flow. It does not contain a credential and does not call Composio directly from browser JavaScript.

## Verification

The private upstream has live receipts proving the client can negotiate the Composio MCP endpoint, list routing tools, search app tools, and execute an app-tool flow. The public `VERIFICATION.md` preserves the reproducible method without publishing private account aliases, IDs, filenames, or credentials.

## Upstream / public split

Private working upstream: `Lokivelli-try2stopme-mcp`  
Public credential-free distribution: `LokivellisMcpHookup`

The private repository remains the operator-side working copy. This public repository is the reusable, secret-free distribution.

## License / platform terms

No license is granted beyond what is stated by the repository owner. Composio and connected applications remain governed by their own terms, permissions, APIs, and rate limits.
## Supabase mailbox + second brain

The public distribution includes the secret-free Supabase mailbox / second-brain client and configuration contract. See `SECOND_BRAIN.md` and `client/supabase_mailbox_brain.py`. Supply your own Supabase project, publishable key, and authenticated seat JWT through environment variables only.

## Sister Stack Playground

The additive playground lives in `playground/` and the loopback adapter in `bridge/`.

Integrated Termux launch:

```bash
bash bridge/run_termux.sh
```

Then open `http://127.0.0.1:8765/playground/`.

The v0.2 line adds the `lvx.sister-stack.v1` envelope, BroadcastChannel fast lane, live wterm browser sandbox seat, Forge Control Plane adapter, mailbox/second-brain cockpit, workspace dock, and receipt views while preserving the existing runtime boundaries. Static preview remains available with `python3 -m http.server 8765`, but bridge-backed controls correctly remain HOLD in that mode.

## Loopback bridge safety

`bridge/server.py` injects the Forge token and the seat JWT server-side, so every request it accepts acts with those credentials. It answers only requests addressed to loopback, sent from its own page or from a local tool (no `Origin`), carrying `Content-Type: application/json`. A website open in the phone's browser can no longer start Forge tunnels or write to the mailbox or second brain through it; `bridge/test_bridge.py` covers that.

## Playground safety

- The playground only takes `postMessage` envelopes from its own origin. Anything else is refused, with a `refused_foreign_origin` receipt.
- The wterm seat runs from a vendored, reproducible bundle (`playground/vendor/`, see its README for rebuild and sha256), with no CDN code at runtime.
- `playground/security_e2e.mjs` proves both in a real browser, along with the bridge refusal.
