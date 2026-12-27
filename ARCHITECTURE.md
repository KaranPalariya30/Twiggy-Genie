# Architecture

```text
External MCP clients ──> MCP server (/mcp) ──> Commerce API ──> PostgreSQL
Genie web ──> Agent ──> MCP server
Genie web ──> Commerce API (login, cart, orders)
```

Hosted, the three Python services run behind one port (`deploy/gateway.py`).

**Why is the confirmation ID in backend code?** A prompt can be ignored. The server issues an ID
bound to the user, cart version, prices and address; it expires and works once.

**Ask or act?** The model asks when a request is too vague to search. This is a prompt rule, not code.

**Allergens and diet.** `policies.py` filters every search and re-checks cart add, view and order.
A missing allergen list is never treated as safe.

**Prompt injection.** Restaurant descriptions are not returned by the API. Names are treated as
data, and no text can bypass the server checks.

**MCP authentication.** A bearer token is verified with the Commerce API and forwarded on each
call. The MCP server has no database access.

**One server for all clients.** Genie is itself an MCP client, using the same eight tools.

**Delivery ETA.** Preparation time plus straight-line distance × 1.3 at 25 km/h.

**Order simulator.** Status is derived from the time since placement; cancel is allowed until
preparation starts.

## Known limits

- MCP clients without elicitation confirm in chat, which the server cannot verify.
- Restrictions typed in chat but missing from the profile rely on the model.
- Chat sessions are in memory, so the backend runs as one instance.
- Reply text is not streamed word by word; tool steps are.
- No login rate limiting or token revocation.
