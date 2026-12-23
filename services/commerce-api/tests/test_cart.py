from datetime import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from commerce_api.core.config import get_settings
from commerce_api.models import Dish, Restaurant


@pytest.fixture(autouse=True)
def catalogue(db: Session) -> None:
    for rid, city, is_open in (("C-a", "Pune", True), ("C-b", "Pune", True),
                               ("C-shut", "Pune", False), ("C-far", "Delhi", True)):
        db.add(
            Restaurant(
                id=rid, name=rid, city=city, cuisine="Test", description="x", lat=18.5,
                lng=73.8, rating=4, opens_at=time(10), closes_at=time(23),
                is_open=is_open, price_band=1,
            )
        )
    db.flush()
    for dish_id, rid, veg_type, allergens, price in (
        ("C-1", "C-a", "veg", [], 250), ("C-2", "C-a", "veg", ["peanut"], 100),
        ("C-3", "C-a", "nonveg", [], 100), ("C-4", "C-b", "veg", [], 150),
        ("C-5", "C-shut", "veg", [], 100), ("C-6", "C-far", "veg", [], 100),
    ):
        db.add(
            Dish(
                id=dish_id, restaurant_id=rid, name=dish_id, veg_type=veg_type,
                jain_friendly=False, spice_level=1, allergens=allergens, price=price,
                prep_minutes=10, rating=4,
            )
        )
    db.flush()


def new_user(client: TestClient, **profile: Any) -> dict[str, str]:
    body = {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 500, **profile}
    token = client.post("/api/eval/token", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def add(client: TestClient, headers: dict[str, str], dish_id: str, **extra: Any) -> Any:
    return client.post("/api/cart/items", json={"dish_id": dish_id, **extra}, headers=headers)


def test_add_update_remove_and_version(client: TestClient) -> None:
    user = new_user(client)
    first = add(client, user, "C-1").json()
    again = add(client, user, "C-1").json()
    assert (first["version"], again["version"]) == (1, 2)
    assert again["items"][0]["quantity"] == 2
    assert again["total"] == "500.00"

    url = f"/api/cart/items/{again['items'][0]['item_id']}"
    three = client.patch(url, json={"quantity": 3}, headers=user).json()
    assert three["over_budget"] is True

    empty = client.delete(url, headers=user).json()
    assert empty["items"] == [] and empty["restaurant_id"] is None
    assert empty["version"] == 4


@pytest.mark.parametrize(
    ("dish_id", "status"),
    [("C-2", 422), ("C-3", 422), ("C-5", 409), ("C-6", 409), ("NOPE", 404)],
)
def test_unsafe_or_unorderable_dishes_are_refused(
    client: TestClient, dish_id: str, status: int
) -> None:
    user = new_user(client)

    assert add(client, user, dish_id).status_code == status
    assert client.get("/api/cart", headers=user).json()["items"] == []


def test_switching_restaurant_needs_replace_flag(client: TestClient) -> None:
    user = new_user(client)
    add(client, user, "C-1")

    assert add(client, user, "C-4").status_code == 409
    swapped = add(client, user, "C-4", replace_cart=True).json()
    assert [line["dish_id"] for line in swapped["items"]] == ["C-4"]


def test_profile_change_is_caught_in_an_existing_cart(client: TestClient) -> None:
    user = new_user(client, allergens=[])
    add(client, user, "C-2")

    client.patch("/api/me/profile", json={"allergens": ["peanut"]}, headers=user)
    cart = client.get("/api/cart", headers=user).json()

    assert cart["items"][0]["problems"]
    assert cart["problems"]


def test_one_user_cannot_touch_anothers_cart(client: TestClient) -> None:
    owner, stranger = new_user(client), new_user(client)
    item_id = add(client, owner, "C-1").json()["items"][0]["item_id"]
    url = f"/api/cart/items/{item_id}"

    assert client.get("/api/cart", headers=stranger).json()["items"] == []
    assert client.delete(url, headers=stranger).status_code == 404
    assert client.patch(url, json={"quantity": 5}, headers=stranger).status_code == 404
    assert client.get("/api/cart", headers=owner).json()["items"][0]["quantity"] == 1


def test_fee_and_large_order_flag(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "delivery_fee", 30)
    user = new_user(client)

    small = add(client, user, "C-1").json()
    big = add(client, user, "C-1", quantity=8).json()

    assert small["total"] == "280.00" and small["needs_extra_confirmation"] is False
    assert big["total"] == "2280.00" and big["needs_extra_confirmation"] is True


@pytest.mark.parametrize("quantity", [0, -1, 21])
def test_quantity_limits(client: TestClient, quantity: int) -> None:
    assert add(client, new_user(client), "C-1", quantity=quantity).status_code == 422


def test_cart_requires_login(client: TestClient) -> None:
    assert client.get("/api/cart").status_code == 401
