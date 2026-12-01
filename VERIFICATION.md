# Public verification record

This file intentionally preserves the reproducible verification method while removing operator-specific account aliases, file IDs, folder IDs, filenames, and credentials.

## Verified capabilities in the private upstream

The upstream client successfully:

1. Negotiated MCP over Streamable HTTP with `https://connect.composio.dev/mcp`.
2. Listed the Composio routing/meta-tool set.
3. Used `COMPOSIO_SEARCH_TOOLS` to locate app capabilities.
4. Confirmed that connected applications can be discovered through the account.
5. Executed an app-tool operation through `COMPOSIO_MULTI_EXECUTE_TOOL`.

## Reproduce on your own account

```bash
export COMPOSIO_API_KEY='YOUR_KEY_HERE'
python3 client/mcp_client.py list-tools
```

Then create an arguments file for `COMPOSIO_SEARCH_TOOLS`, inspect the returned schema, and execute a harmless read-only app tool first.

## What is deliberately not published

- API keys or tokens
- account aliases
- connected-account identifiers
- private filenames
- private file/folder IDs
- operator-specific execution payloads containing private data

A public clone should be treated as unverified for your account until you reproduce the live calls with your own credentials.
