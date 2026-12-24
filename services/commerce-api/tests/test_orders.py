import uuid
from datetime import UTC, datetime, time, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from commerce_api.models import Dish, OrderConfirmation, Restaurant


@pytest.fixture(autouse=True)
def catalogue(db: Session) -> None:
    db.add(
        Restaurant(
            id="O-r", name="O-r", city="Pune", cuisine="Test", description="x", lat=18.5,
            lng=73.8, rating=4, opens_at=time(10), closes_at=time(23), is_open=True, price_band=1,
        )
    )
    db.flush()
    db.add(
        Dish(
            id="O-d", restaurant_id="O-r", name="O-d", veg_type="veg", jain_friendly=False,
            spice_level=1, allergens=["dairy"], price=250, prep_minutes=10, rating=4,
        )
    )
    db.flush()


def new_user(client: TestClient) -> dict[str, str]:
    body = {"diet": "veg", "allergens": [], "city": "Pune"}
    token = client.post("/api/eval/token", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def preview_with(client: TestClient, user: dict[str, str], quantity: int = 1) -> dict[str, Any]:
    body = {"dish_id": "O-d", "quantity": quantity}
    assert client.post("/api/cart/items", json=body, headers=user).status_code == 200
    response = client.post("/api/orders/preview", headers=user)
    assert response.status_code == 200
    return response.json()


def place(client: TestClient, user: dict[str, str], confirmation_id: str) -> Any:
    return client.post("/api/orders", json={"confirmation_id": confirmation_id}, headers=user)


def code(response: Any) -> str:
    return response.json()["detail"]["code"]


def test_order_is_placed_once_and_cart_is_emptied(client: TestClient) -> None:
    user = new_user(client)
    ticket = preview_with(client, user, 2)["confirmation_id"]

    placed = place(client, user, ticket)

    assert placed.status_code == 201
    assert placed.json()["total"] == "500.00"
    assert placed.json()["status"] == "PLACED"
    assert client.get("/api/cart", headers=user).json()["items"] == []
    assert code(place(client, user, ticket)) == "confirmation_used"
    assert len(client.get("/api/orders", headers=user).json()) == 1


def test_missing_or_made_up_confirmation(client: TestClient) -> None:
    user = new_user(client)
    preview_with(client, user)

    assert client.post("/api/orders", json={}, headers=user).status_code == 422
    assert place(client, user, "yes").status_code == 422
    assert code(place(client, user, str(uuid.uuid4()))) == "confirmation_invalid"


def test_another_users_confirmation_is_useless(client: TestClient) -> None:
    owner, thief = new_user(client), new_user(client)
    ticket = preview_with(client, owner)["confirmation_id"]

    assert code(place(client, thief, ticket)) == "confirmation_invalid"
    assert place(client, owner, ticket).status_code == 201


def test_expired_confirmation(client: TestClient, db: Session) -> None:
    user = new_user(client)
    ticket = preview_with(client, user)["confirmation_id"]
    row = db.get(OrderConfirmation, uuid.UUID(ticket))
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()

    assert code(place(client, user, ticket)) == "confirmation_expired"


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("cart", "cart_changed"),
        ("price", "cart_changed"),
        ("allergy", "cart_not_orderable"),
        ("closed", "cart_not_orderable"),
    ],
)
def test_anything_changing_after_preview_blocks_the_order(
    client: TestClient, db: Session, change: str, expected: str
) -> None:
    user = new_user(client)
    ticket = preview_with(client, user)["confirmation_id"]

    if change == "cart":
        client.post("/api/cart/items", json={"dish_id": "O-d"}, headers=user)
    elif change == "price":
        db.get(Dish, "O-d").price = 999
        db.commit()
    elif change == "allergy":
        client.patch("/api/me/profile", json={"allergens": ["dairy"]}, headers=user)
    else:
        db.get(Restaurant, "O-r").is_open = False
        db.commit()

    assert code(place(client, user, ticket)) == expected
    assert client.get("/api/orders", headers=user).json() == []


def test_large_order_needs_a_second_confirmation(client: TestClient) -> None:
    user = new_user(client)
    preview = preview_with(client, user, 9)  # 2250
    assert preview["extra_confirmation_required"] is True

    first = place(client, user, preview["confirmation_id"])
    assert code(first) == "extra_confirmation_required"
    assert client.get("/api/orders", headers=user).json() == []
    assert code(place(client, user, preview["confirmation_id"])) == "confirmation_used"

    second = place(client, user, first.json()["detail"]["confirmation_id"])
    assert second.status_code == 201


def test_empty_cart_cannot_be_previewed(client: TestClient) -> None:
    assert code(client.post("/api/orders/preview", headers=new_user(client))) == "cart_empty"


def test_order_keeps_its_price_and_is_private(client: TestClient, db: Session) -> None:
    owner, stranger = new_user(client), new_user(client)
    order_id = place(client, owner, preview_with(client, owner)["confirmation_id"]).json()["id"]
    db.get(Dish, "O-d").price = 999
    db.commit()

    url = f"/api/orders/{order_id}"
    assert client.get(url, headers=owner).json()["items"][0]["unit_price"] == "250.00"
    assert client.get(url, headers=stranger).status_code == 404


def test_pending_confirmation_can_be_read_without_using_it(client: TestClient) -> None:
    owner, stranger = new_user(client), new_user(client)
    ticket = preview_with(client, owner)["confirmation_id"]
    url = f"/api/orders/confirmations/{ticket}"

    assert client.get(url, headers=owner).json()["cart"]["total"] == "250.00"
    assert code(client.get(url, headers=stranger)) == "confirmation_invalid"
    assert place(client, owner, ticket).status_code == 201
    assert code(client.get(url, headers=owner)) == "confirmation_used"
