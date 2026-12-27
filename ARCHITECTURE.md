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

## Data model

```mermaid
erDiagram
  users ||--|| user_profiles : has
  users ||--o{ addresses : saves
  users ||--o| carts : owns
  users ||--o{ order_confirmations : gets
  users ||--o{ orders : places
  restaurants ||--o{ dishes : serves
  carts ||--o{ cart_items : contains
  dishes ||--o{ cart_items : "added as"
  restaurants ||--o{ orders : receives
  order_confirmations ||--o| orders : authorises
  orders ||--o{ order_items : contains
  orders ||--o{ order_events : records
```

Dishes keep veg type, Jain flag, spice, allergens and price. A cart has a version number. Orders
copy names and prices, so history does not change when the menu does.

## Trade-offs

| Choice | Gain | Cost |
|---|---|---|
| SQL filtering, no vector search | Exact, testable safety rules | No fuzzy "something nice" search |
| Confirmation stored in PostgreSQL | Single use, survives restarts | Extra table and round trip |
| Chat sessions in memory, no Redis | Fewer moving parts | One instance; lost on restart |
| Three services behind one gateway | One free web service | They scale and fail together |
| Status computed from time | No background worker | Simulated, updates when viewed |
| Elicitation with chat fallback | Works with more MCP clients | Fallback approval is unverifiable |

## Known limits

- MCP clients without elicitation confirm in chat, which the server cannot verify.
- Restrictions typed in chat but missing from the profile rely on the model.
- Chat sessions are in memory, so the backend runs as one instance.
- Reply text is not streamed word by word; tool steps are.
- No login rate limiting or token revocation.
