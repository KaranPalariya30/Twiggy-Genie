# 0002: How an order gets human approval over MCP

Status: accepted

## Decision

- `place_order` asks through MCP elicitation when the client declares form support. Only an explicit yes places the order; no, decline and cancel place nothing.
- The answer is not a tool argument, so the model cannot fill it in.
- Orders above the large-order limit are asked twice and still use two backend confirmation IDs.
- Clients without elicitation get the full preview and are told to ask the user in the conversation.
- The Commerce API checks ownership, expiry, cart version, fingerprint and single use in every case.

## Limits

- In the conversation fallback the server cannot verify that a person said yes. A careless or manipulated AI could preview and place on its own. `MCP_APPROVAL=required` closes this by refusing such clients.
- Elicitation trusts the client application to show the question to a person.
- `cancel_order` does not prompt.

## Consequence for Genie

Genie will connect as an MCP client that supports elicitation and answer it from a Confirm button, so it uses the same path as external clients.
