"""Rules the agent enforces in code, whatever the model decides.

Diet, allergen and confirmation checks live in the Commerce API. Human approval is
asked by the MCP server. This adds the conversational rule: show the preview and
let the user reply before trying to place the order.
"""


class TurnPolicy:
    def __init__(self) -> None:
        self.previewed_this_turn = False

    def blocked(self, tool: str) -> str | None:
        """Return why a call is not allowed now, or None."""
        if tool == "place_order" and self.previewed_this_turn:
            return (
                "Not allowed yet: show the user this preview and wait for their reply "
                "before calling place_order."
            )
        return None

    def record(self, tool: str, succeeded: bool) -> None:
        if tool == "preview_order" and succeeded:
            self.previewed_this_turn = True
