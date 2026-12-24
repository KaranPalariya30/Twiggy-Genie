import uuid
from typing import Annotated

from mcp.server.elicitation import ElicitationResult
from mcp.server.mcpserver import Context, MCPServer, Resolve
from mcp_types import ToolAnnotations

from mcp_server.approval import Approval, approved, build_resolvers, refused, uses_elicitation
from mcp_server.commerce import Commerce, CommerceError
from mcp_server.schemas import Order, PlaceResult, Preview, Tracking

ASK_IN_CHAT = (
    "Show the user every item, the total and the address, then ask them to confirm. "
    "Call place_order only after the user replies with a clear yes. Your own message "
    "is not approval."
)
ASK_BY_PROMPT = (
    "Show the user this preview and ask them to confirm. Call place_order after they "
    "reply; the client will also ask them to approve it."
)


def register(server: MCPServer, commerce: Commerce) -> None:
    first_approval, large_order_approval = build_resolvers(commerce)

    @server.tool()
    async def preview_order(ctx: Context) -> Preview:
        """Required before ordering. Returns the full order and a confirmation_id."""
        data = await commerce.request("POST", "/api/orders/preview")
        by_prompt = uses_elicitation(ctx)
        return Preview.model_validate(
            data
            | {
                "approval_method": "elicitation" if by_prompt else "conversation",
                "next_step": ASK_BY_PROMPT if by_prompt else ASK_IN_CHAT,
            }
        )

    @server.tool(annotations=ToolAnnotations(destructive_hint=True))
    async def place_order(
        confirmation_id: str,
        first: Annotated[ElicitationResult[Approval], Resolve(first_approval)],
        second: Annotated[ElicitationResult[Approval], Resolve(large_order_approval)],
    ) -> PlaceResult:
        """Place the previewed order. Only call after the user has clearly agreed."""
        if refused(first) or refused(second):
            return PlaceResult(
                outcome="not_approved", message="The user did not approve. Nothing was ordered."
            )
        try:
            order = await _place(confirmation_id)
        except CommerceError as error:
            if error.code != "extra_confirmation_required":
                raise
            new_id = error.extra["confirmation_id"]
            if not approved(second):
                return PlaceResult(
                    outcome="needs_second_approval",
                    confirmation_id=new_id,
                    message=(
                        "Large order. Ask the user to approve the total again, and only after "
                        "their yes call place_order with this new confirmation_id."
                    ),
                )
            order = await _place(new_id)  # the human already said yes twice
        return PlaceResult(outcome="placed", message="Order placed.", order=order)

    async def _place(confirmation_id: str) -> Order:
        body = {"confirmation_id": confirmation_id}
        return Order.model_validate(await commerce.request("POST", "/api/orders", json=body))

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def track_order(order_id: uuid.UUID) -> Tracking:
        """Status and timeline of one of this user's orders."""
        data = await commerce.request("GET", f"/api/orders/{order_id}/tracking")
        return Tracking.model_validate(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True))
    async def cancel_order(order_id: uuid.UUID) -> Order:
        """Cancel an order that is not being prepared yet. Ask the user first."""
        data = await commerce.request("POST", f"/api/orders/{order_id}/cancel")
        return Order.model_validate(data)
