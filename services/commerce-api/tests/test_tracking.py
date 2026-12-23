import uuid
from datetime import UTC, datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from commerce_api.core.config import get_settings
from commerce_api.models import Dish, Order, Restaurant


@pytest.fixture(autouse=True)
def setup(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "simulator_step_seconds", 60)
    db.add(
        Restaurant(
            id="K-r", name="K-r", city="Pune", cuisine="Test", description="x", lat=18.5,
            lng=73.8, rating=4, opens_at=time(10), closes_at=time(23), is_open=True, price_band=1,
        )
    )
    db.flush()
    db.add(
        Dish(
            id="K-d", restaurant_id="K-r", name="K-d", veg_type="veg", jain_friendly=False,
            spice_level=1, allergens=[], price=100, prep_minutes=10, rating=4,
        )
    )
    db.flush()


def order(client: TestClient) -> tuple[dict[str, str], str]:
    body = {"diet": "veg", "allergens": [], "city": "Pune"}
    token = client.post("/api/eval/token", json=body).json()["token"]
    user = {"Authorization": f"Bearer {token}"}
    client.post("/api/cart/items", json={"dish_id": "K-d"}, headers=user)
    ticket = client.post("/api/orders/preview", headers=user).json()["confirmation_id"]
    placed = client.post("/api/orders", json={"confirmation_id": ticket}, headers=user)
    return user, placed.json()["id"]


def age(db: Session, order_id: str, seconds: int) -> None:
    db.get(Order, uuid.UUID(order_id)).created_at = datetime.now(UTC) - timedelta(seconds=seconds)
    db.commit()


@pytest.mark.parametrize(
    ("seconds", "status"),
    [(0, "PLACED"), (70, "ACCEPTED"), (130, "PREPARING"), (250, "OUT_FOR_DELIVERY"),
     (400, "DELIVERED")],
)
def test_status_follows_the_clock(
    client: TestClient, db: Session, seconds: int, status: str
) -> None:
    user, order_id = order(client)
    age(db, order_id, seconds)

    first = client.get(f"/api/orders/{order_id}/tracking", headers=user).json()
    again = client.get(f"/api/orders/{order_id}/tracking", headers=user).json()

    assert first["status"] == status
    assert first["timeline"][-1]["status"] == status
    assert len(again["timeline"]) == len(first["timeline"])  # no duplicate events


@pytest.mark.parametrize(("seconds", "allowed"), [(0, True), (70, True), (130, False)])
def test_cancel_only_before_preparation(
    client: TestClient, db: Session, seconds: int, allowed: bool
) -> None:
    user, order_id = order(client)
    age(db, order_id, seconds)

    response = client.post(f"/api/orders/{order_id}/cancel", headers=user)

    assert response.status_code == (200 if allowed else 409)


def test_cancelled_order_stays_cancelled(client: TestClient, db: Session) -> None:
    user, order_id = order(client)
    client.post(f"/api/orders/{order_id}/cancel", headers=user)
    age(db, order_id, 999)

    body = client.get(f"/api/orders/{order_id}/tracking", headers=user).json()

    assert body["status"] == "CANCELLED" and body["can_cancel"] is False
    assert body["estimated_delivery_at"] is None
    assert client.post(f"/api/orders/{order_id}/cancel", headers=user).status_code == 409


def test_strangers_cannot_track_or_cancel(client: TestClient) -> None:
    _, order_id = order(client)
    stranger, _ = order(client)

    assert client.get(f"/api/orders/{order_id}/tracking", headers=stranger).status_code == 404
    assert client.post(f"/api/orders/{order_id}/cancel", headers=stranger).status_code == 404
