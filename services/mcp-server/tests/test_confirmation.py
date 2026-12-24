"""Approval behaviour against a fake Commerce API: no database needed."""

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from conftest import serve
from mcp_client import Human, run

from mcp_server.config import Settings, get_settings
from mcp_server.server import create_app

CART = {
    "version": 1, "restaurant_id": "R1", "restaurant_name": "Test Cafe",
    "items": [{"item_id": "i1", "dish_id": "D1", "name": "Dosa", "unit_price": "100.00",
               "quantity": 1, "line_total": "100.00", "allergens": [], "problems": []}],
    "subtotal": "100.00", "delivery_fee": "0", "total": "100.00", "eta_minutes": 20,
    "problems": [], "budget": None, "over_budget": False, "needs_extra_confirmation": False,
}
ORDER = {
    "id": "o1", "status": "PLACED", "restaurant_name": "Test Cafe", "delivery_to": "Home",
    "total": "100.00", "eta_minutes": 20, "items": [],
}


class FakeCommerce:
    def __init__(self) -> None:
        self.large = False
        self.placed: list[str] = []  # confirmation ids sent to POST /api/orders

    def preview(self, confirmation_id: str) -> dict[str, Any]:
        return {
            "confirmation_id": confirmation_id, "expires_at": "2030-01-01T00:00:00Z",
            "delivery_to": "Home", "cart": CART,
            "extra_confirmation_required": self.large and confirmation_id == "c1",
        }

    def __call__(self, request: httpx.Request) -> httpx.Response:
        token = request.headers.get("authorization", "")
        if token != "Bearer good":
            return httpx.Response(401, json={"detail": "Not authenticated"})
        path = request.url.path
        if path == "/api/me":
            return httpx.Response(200, json={"email": "a@example.com"})
        if path == "/api/orders/preview":
            return httpx.Response(200, json=self.preview("c1"))
        if path.startswith("/api/orders/confirmations/"):
            return httpx.Response(200, json=self.preview(path.rsplit("/", 1)[1]))
        if path == "/api/orders":
            confirmation_id = json.loads(request.content)["confirmation_id"]
            self.placed.append(confirmation_id)
            if self.large and confirmation_id == "c1":
                detail = {"code": "extra_confirmation_required", "message": "large",
                          "confirmation_id": "c2"}
                return httpx.Response(409, json={"detail": detail})
            return httpx.Response(201, json=ORDER)
        return httpx.Response(404, json={"detail": "Not Found"})


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, FakeCommerce]]:
    monkeypatch.setattr(get_settings(), "mcp_approval", "auto")
    fake = FakeCommerce()
    client = httpx.AsyncClient(transport=httpx.MockTransport(fake), base_url="http://commerce")
    with serve(create_app(Settings(), client)) as url:
        yield url, fake


async def preview_then_place(client: Any) -> tuple[dict, dict]:
    preview = (await client.call_tool("preview_order", {})).structured_content
    result = await client.call_tool(
        "place_order", {"confirmation_id": preview["confirmation_id"]}
    )
    return preview, result.structured_content


# "auto" uses the newest protocol; "legacy" is the older one most desktop clients speak.
PROTOCOLS = ["auto", "legacy"]


@pytest.mark.parametrize("protocol", PROTOCOLS)
def test_supported_client_approves(server: tuple, protocol: str) -> None:
    url, fake = server
    human = Human("yes")

    preview, result = run(url, "good", preview_then_place, human, protocol)

    assert preview["approval_method"] == "elicitation"
    assert result["outcome"] == "placed"
    assert fake.placed == ["c1"]
    assert "Dosa" in human.prompts[0] and "100.00" in human.prompts[0]


@pytest.mark.parametrize("protocol", PROTOCOLS)
@pytest.mark.parametrize("answer", ["no", "decline", "cancel"])
def test_anything_but_yes_orders_nothing(server: tuple, protocol: str, answer: str) -> None:
    url, fake = server

    _, result = run(url, "good", preview_then_place, Human(answer), protocol)

    assert result["outcome"] == "not_approved"
    assert fake.placed == []


@pytest.mark.parametrize("protocol", PROTOCOLS)
def test_unsupported_client_uses_the_conversation(server: tuple, protocol: str) -> None:
    url, fake = server

    preview, result = run(url, "good", preview_then_place, None, protocol)

    assert preview["approval_method"] == "conversation"
    assert "clear yes" in preview["next_step"]
    assert preview["cart"]["items"][0]["name"] == "Dosa"
    assert result["outcome"] == "placed"
    assert fake.placed == ["c1"]


def test_required_mode_refuses_unsupported_client(
    server: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    url, fake = server
    monkeypatch.setattr(get_settings(), "mcp_approval", "required")

    async def place(client: Any) -> Any:
        return await client.call_tool("place_order", {"confirmation_id": "c1"})

    result = run(url, "good", place, None)

    assert result.is_error and "approval_unavailable" in result.content[0].text
    assert fake.placed == []


@pytest.mark.parametrize("protocol", PROTOCOLS)
def test_large_order_is_approved_twice(server: tuple, protocol: str) -> None:
    url, fake = server
    fake.large = True
    human = Human("yes", "yes")

    _, result = run(url, "good", preview_then_place, human, protocol)

    assert result["outcome"] == "placed"
    assert len(human.prompts) == 2
    assert fake.placed == ["c1", "c2"]


def test_large_order_second_no(server: tuple) -> None:
    url, fake = server
    fake.large = True

    _, result = run(url, "good", preview_then_place, Human("yes", "no"))

    assert result["outcome"] == "not_approved"
    assert fake.placed == []


def test_large_order_without_elicitation_needs_another_turn(server: tuple) -> None:
    url, fake = server
    fake.large = True

    _, result = run(url, "good", preview_then_place, None)

    assert result["outcome"] == "needs_second_approval"
    assert result["confirmation_id"] == "c2"
    assert fake.placed == ["c1"]


def test_model_cannot_pass_its_own_approval(server: tuple) -> None:
    url, fake = server

    async def sneaky(client: Any) -> Any:
        tools = (await client.list_tools()).tools
        schema = next(t for t in tools if t.name == "place_order").input_schema
        await client.call_tool(
            "place_order", {"confirmation_id": "c1", "first": {"approve": True}}
        )
        return schema

    schema = run(url, "good", sneaky, Human("no"))

    assert list(schema["properties"]) == ["confirmation_id"]
    assert fake.placed == []


def test_exactly_the_eight_tools(server: tuple) -> None:
    async def names(client: Any) -> set[str]:
        return {tool.name for tool in (await client.list_tools()).tools}

    assert run(server[0], "good", names, None) == {
        "search_restaurants", "get_menu", "add_to_cart", "view_cart",
        "preview_order", "place_order", "track_order", "cancel_order",
    }


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_bad_token_is_rejected(server: tuple, headers: dict[str, str]) -> None:
    response = httpx.post(f"{server[0]}/mcp", json={}, headers=headers)

    assert response.status_code == 401
