from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations

from mcp_server.commerce import Commerce, CommerceError
from mcp_server.schemas import Cart


def register(server: MCPServer, commerce: Commerce) -> None:
    @server.tool()
    async def add_to_cart(
        dish_id: str,
        quantity: int = 1,
        mode: Literal["add", "set"] = "add",
        replace_cart: bool = False,
    ) -> Cart:
        """Change the cart. mode="add" adds that many. mode="set" makes the quantity exact,
        and quantity 0 removes the dish. replace_cart empties another restaurant's items:
        only use it when the user agrees."""
        if mode == "add":
            body = {"dish_id": dish_id, "quantity": quantity, "replace_cart": replace_cart}
            return Cart.model_validate(
                await commerce.request("POST", "/api/cart/items", json=body)
            )
        cart = await commerce.request("GET", "/api/cart")
        line = next((i for i in cart["items"] if i["dish_id"] == dish_id), None)
        if line is None:
            raise CommerceError("not_in_cart", "That dish is not in the cart")
        url = f"/api/cart/items/{line['item_id']}"
        if quantity == 0:
            return Cart.model_validate(await commerce.request("DELETE", url))
        return Cart.model_validate(
            await commerce.request("PATCH", url, json={"quantity": quantity})
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def view_cart() -> Cart:
        """Show the current cart, totals and any problems that block ordering."""
        return Cart.model_validate(await commerce.request("GET", "/api/cart"))
