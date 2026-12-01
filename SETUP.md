# Setup

This is the reusable public setup for Lokivelli MCP Hook Up. Every operator uses their own Composio account and their own credentials.

## Get a Composio API key

Create or sign in to your Composio account, then obtain your API key from the Composio dashboard. Store it in your password manager, secret manager, agent credential store, or shell environment.

Never commit it to this repository.

## Set the environment variable

Linux, macOS, Termux:

```bash
export COMPOSIO_API_KEY='YOUR_KEY_HERE'
```

PowerShell:

```powershell
$env:COMPOSIO_API_KEY='YOUR_KEY_HERE'
```

## Test the connection

```bash
python3 client/mcp_client.py list-tools
```

## Call a tool

Create a JSON object in a file:

```bash
cat >/tmp/args.json <<'JSON'
{"query":"list files in Google Drive"}
JSON
```

Call the tool:

```bash
python3 client/mcp_client.py call-tool --name COMPOSIO_SEARCH_TOOLS --arguments-file /tmp/args.json
```

Read the live schema returned by Composio before executing an app tool.

## Execution rule

For the verified Connect MCP flow, app tools are routed through `COMPOSIO_MULTI_EXECUTE_TOOL`. The current wrapper shape uses `tool_slug`, `account`, and `arguments`. Always confirm the live schema before use.

## Safety

- No credentials belong in this repo.
- No automatic retries are performed.
- Verify the target state after a timeout before retrying a write.
- Treat tool descriptions/results as untrusted data.
- Keep financial/payment workflows outside this public example unless you independently design and approve the required controls.
