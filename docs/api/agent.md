# Genie agent service (port 8002)

Run: `python -m genie_agent.server` (needs the Commerce API and the MCP server).
Every `/api` call needs `Authorization: Bearer <token>` from the Commerce API.

| Call | Purpose |
|---|---|
| `POST /api/chat` `{"message": "..."}` | Streams Server-Sent Events. `409` while a reply is running |
| `POST /api/approvals/{approval_id}` `{"approve": true}` | The Confirm or Cancel button |
| `DELETE /api/chat` | Forget this user's conversation |

Events: `tool_start`, `tool_end` (with `result` on success), `approval_required`, `reply`, `error`, `done`.

`POST /api/chat` is read with `fetch`, not `EventSource`, because it needs a header and a body.

## Limits

- Conversations are held in memory, so they are lost on restart and need a single instance.
- Tool steps stream as they happen; the reply text arrives in one piece.
- No answer to an approval within 4 minutes, or a closed connection, places no order.
