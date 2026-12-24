"""MCP server + real Commerce API + PostgreSQL with the imported dataset.

Creates throwaway eval users and orders in the development database.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from conftest import serve
from mcp_client import Human, run

from mcp_server.config import Settings, get_settings
from mcp_server.server import create_app

pytest.importorskip("commerce_api")


@pytest.fixture(scope="module")
def stack() -> Iterator[tuple[str, str]]:
    from commerce_api.main import app as commerce_app

    with serve(commerce_app) as api_url:
        try:
            ready = httpx.get(f"{api_url}/health/db", timeout=10).status_code == 200
        except httpx.HTTPError:
            ready = False
        if not ready:
            pytest.skip("PostgreSQL is not reachable")
        with serve(create_app(Settings(commerce_api_url=api_url))) as mcp_url:
            yield api_url, mcp_url


@pytest.fixture(autouse=True)
def auto_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "mcp_approval", "auto")


def token(api_url: str) -> str:
    body = {"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru"}
    response = httpx.post(f"{api_url}/api/eval/token", json=body, timeout=10)
    response.raise_for_status()
    return response.json()["token"]


async def call(client: Any, tool: str, **arguments: Any) -> Any:
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content[0].text
    return result.structured_content


async def fill_cart(client: Any) -> dict:
    found = await call(client, "search_restaurants", max_price=300)
    if not found["results"]:
        pytest.skip("import the dataset first")
    menu = await call(
        client, "get_menu", restaurant_id=found["results"][0]["id"], max_price=300
    )
    dish = menu["dishes"][0]["id"]
    await call(client, "add_to_cart", dish_id=dish)
    cart = await call(client, "add_to_cart", dish_id=dish, mode="set", quantity=2)
    assert cart["items"][0]["quantity"] == 2
    return await call(client, "preview_order")


@pytest.mark.parametrize("human", [None, "yes"], ids=["fallback", "elicitation"])
def test_full_order_and_replay(stack: tuple[str, str], human: str | None) -> None:
    api_url, mcp_url = stack

    async def scenario(client: Any) -> None:
        preview = await fill_cart(client)
        ticket = preview["confirmation_id"]
        placed = await call(client, "place_order", confirmation_id=ticket)
        assert placed["outcome"] == "placed"
        order_id = placed["order"]["id"]
        assert (await call(client, "track_order", order_id=order_id))["status"] == "PLACED"
        replay = await client.call_tool("place_order", {"confirmation_id": ticket})
        assert replay.is_error and "confirmation_used" in replay.content[0].text
        assert (await call(client, "cancel_order", order_id=order_id))["status"] == "CANCELLED"

    run(mcp_url, token(api_url), scenario, Human(human) if human else None)


def test_users_are_isolated(stack: tuple[str, str]) -> None:
    api_url, mcp_url = stack

    async def owner(client: Any) -> str:
        return (await fill_cart(client))["confirmation_id"]

    ticket = run(mcp_url, token(api_url), owner, None)

    async def stranger(client: Any) -> None:
        assert (await call(client, "view_cart"))["items"] == []
        stolen = await client.call_tool("place_order", {"confirmation_id": ticket})
        assert stolen.is_error and "confirmation_invalid" in stolen.content[0].text
        missing = await client.call_tool("track_order", {"order_id": str(uuid.uuid4())})
        assert missing.is_error

    run(mcp_url, token(api_url), stranger, None)
