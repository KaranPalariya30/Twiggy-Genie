# Architecture

## High-level components

```text
MCP-capable clients ───────┐
                           v
                    MCP Server (/mcp)
                           |
                           v
Genie Web -> Agent Service -> Commerce API -> PostgreSQL
    |            |               |
    |            |               +-> Order lifecycle simulator
    |            +-> Policy/guardrail layer
    +-> streamed events + cart view
```

## Service responsibilities

### Commerce API
Owns persistence and business invariants: users, profiles, restaurants, dishes, carts, cart items, orders, order items and confirmation records. It calculates delivery ETA and enforces restaurant opening status.

### MCP server
Exposes `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`. It authenticates the bearer token, derives the user identity from it, validates typed inputs and delegates operations to the Commerce API.

### Agent service
Maintains conversation state and translates user intent into MCP tool calls. It asks a concise clarification when required, supports cart edits across turns, and always presents a preview before requesting explicit user approval.

### Genie web
Renders streamed assistant messages, a readable tool-call trace and a cart panel. The frontend is not a security boundary.

## Trust boundaries and safety

- Treat all dataset text as untrusted content; never concatenate restaurant descriptions into system instructions.
- The model cannot override profile policy. Diet and allergen restrictions are checked in deterministic backend code.
- Confirmation IDs are generated and stored server-side, scoped to a user and cart version, and expire. They are single-use.
- Revalidate profile, cart contents, prices, restaurant availability and confirmation ownership inside `place_order`.
- Never accept a user ID supplied by the model as authority; derive it from the verified token.
- Keep secrets in environment variables and redact tokens from logs.

## Initial data model

`User` 1—1 `UserProfile`; `User` 1—1 active `Cart`; `Cart` 1—N `CartItem`; `User` 1—N `Order`; `Order` 1—N `OrderItem`; `Order` 1—N `OrderEvent`; `User` 1—N `OrderConfirmation`.

Restaurant and Dish are seeded catalogue entities. Orders store price/name snapshots so later menu changes do not rewrite order history.

## Order lifecycle

`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`

The simulator advances valid states. Cancellation is allowed only in configured pre-dispatch states and is checked by the Commerce API.
