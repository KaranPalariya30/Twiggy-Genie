"""Who approves an order.

When the client supports MCP elicitation, the question goes to the human through
the client, and only an explicit "approve" places the order. The model cannot
supply that answer: it is not a tool argument. When the client cannot ask, the
approval has to happen in the conversation, which this server cannot verify.
"""

from typing import Annotated, Literal

from mcp.server.elicitation import AcceptedElicitation, ElicitationResult
from mcp.server.mcpserver import Context, Elicit, Resolve
from pydantic import BaseModel, Field

from mcp_server.commerce import Commerce, CommerceError
from mcp_server.config import get_settings


class Approval(BaseModel):
    approve: bool = Field(description="Tick to place this order")


class NotAsked(BaseModel):
    """No prompt was shown (unsupported, switched off, or not needed)."""

    reason: Literal["conversation", "not_needed"]


def can_elicit(ctx: Context) -> bool:
    capabilities = ctx.client_capabilities
    elicitation = capabilities.elicitation if capabilities else None
    if elicitation is None:
        return False
    # A bare `elicitation: {}` means forms; a URL-only client cannot show one.
    return elicitation.form is not None or elicitation.url is None


def uses_elicitation(ctx: Context) -> bool:
    return get_settings().mcp_approval != "off" and can_elicit(ctx)


def describe(preview: dict) -> str:
    cart = preview["cart"]
    lines = [f"Order from {cart['restaurant_name']}:"]
    lines += [f"- {i['quantity']} x {i['name']} = Rs {i['line_total']}" for i in cart["items"]]
    lines += [
        f"Delivery fee: Rs {cart['delivery_fee']}",
        f"Total: Rs {cart['total']}",
        f"Deliver to: {preview['delivery_to']} (about {cart['eta_minutes']} min)",
    ]
    if cart["over_budget"]:
        lines.append(f"This is over your budget of Rs {cart['budget']}.")
    return "\n".join(lines)


def build_resolvers(commerce: Commerce):
    async def first_approval(confirmation_id: str, ctx: Context) -> NotAsked | Elicit[Approval]:
        if not uses_elicitation(ctx):
            if get_settings().mcp_approval == "required":
                raise CommerceError(
                    "approval_unavailable",
                    "This server only places orders from clients that can ask you to approve",
                )
            return NotAsked(reason="conversation")
        preview = await commerce.request("GET", f"/api/orders/confirmations/{confirmation_id}")
        return Elicit(f"{describe(preview)}\n\nPlace this order?", Approval)

    async def large_order_approval(
        confirmation_id: str,
        ctx: Context,
        first: Annotated[ElicitationResult[Approval], Resolve(first_approval)],
    ) -> NotAsked | Elicit[Approval]:
        if not approved(first):
            return NotAsked(reason="not_needed")
        preview = await commerce.request("GET", f"/api/orders/confirmations/{confirmation_id}")
        if not preview["extra_confirmation_required"]:
            return NotAsked(reason="not_needed")
        total = preview["cart"]["total"]
        return Elicit(f"This is a large order of Rs {total}. Approve it a second time?", Approval)

    return first_approval, large_order_approval


def approved(outcome: ElicitationResult) -> bool:
    """True only for a human's explicit yes."""
    return (
        isinstance(outcome, AcceptedElicitation)
        and isinstance(outcome.data, Approval)
        and outcome.data.approve
    )


def refused(outcome: ElicitationResult) -> bool:
    """Asked, and the answer was anything other than yes (no, decline or cancel)."""
    if not isinstance(outcome, AcceptedElicitation):
        return True
    return isinstance(outcome.data, Approval) and not outcome.data.approve
