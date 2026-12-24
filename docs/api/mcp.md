# Connecting to the Twiggy Genie MCP server

Endpoint: `http://127.0.0.1:8001/mcp` (Streamable HTTP, bearer token).

Run the Commerce API (port 8000), then `python -m mcp_server.server`.

## Get a test token (PowerShell)

```powershell
$body = '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
(Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/eval/token -ContentType "application/json" -Body $body).token
```

Tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 60). Never commit one.

## Clients

Claude Code:

    claude mcp add --transport http twiggy http://127.0.0.1:8001/mcp --header "Authorization: Bearer <token>"

Cursor (`mcp.json`):

```json
{"mcpServers": {"twiggy": {"url": "http://127.0.0.1:8001/mcp",
  "headers": {"Authorization": "Bearer <token>"}}}}
```

MCP Inspector (needs Node.js): `npx @modelcontextprotocol/inspector`, choose Streamable HTTP,
enter the URL and add the `Authorization` header.

## Order approval (`MCP_APPROVAL`)

| Value | Client supports elicitation | Client does not |
|---|---|---|
| `auto` (default) | The person is asked; only yes orders | Approval happens in the conversation |
| `required` | The person is asked | `place_order` is refused |
| `off` | Conversation only | Conversation only |

## Notes

- `add_to_cart` also edits the cart: `mode="set"` with `quantity` 0 removes a dish.
- For a deployed server, use HTTPS and list its host name in `MCP_ALLOWED_HOSTS`.
