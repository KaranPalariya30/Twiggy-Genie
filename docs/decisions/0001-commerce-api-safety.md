# 0001: Safety and order rules live in the Commerce API

Status: accepted

## Decisions

- Diet and allergen rules are plain Python/SQL (`commerce_api/policies.py`), applied on search, cart add, cart view and order placement. External MCP clients bypass our agent, so the agent cannot be the safety boundary.
- Unknown allergen names are rejected. A missing allergen list is never read as "none".
- Restaurant descriptions are not returned by the catalogue API.
- Orders need a server-stored confirmation: user-bound, single-use, short-lived, tied to the cart version and a hash of items, prices, total and address.
- Orders above the large-order limit need a second confirmation ID.
- `is_open` is always enforced; opening hours only when `ENFORCE_OPENING_HOURS=true`.
- ETA is preparation time plus straight-line distance times a road factor, at a fixed speed.
- The order simulator derives status from elapsed time, so no worker or Redis is needed.

## Known limits

- A confirmation ID proves a preview happened, not that a person approved it. The agent and MCP layers still have to get the approval.
- Dish and restaurant names are still untrusted text.
- No login rate limiting, and tokens cannot be revoked before they expire.
- A user with no saved coordinates is assumed to be at the centre of the city's restaurants.
