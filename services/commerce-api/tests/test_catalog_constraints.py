"""Integration tests: need the database running and migrated. Nothing is kept."""

from collections.abc import Iterator
from datetime import time
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from commerce_api.db.session import get_engine
from commerce_api.models import Dish, Restaurant


@pytest.fixture
def session() -> Iterator[Session]:
    try:
        connection = get_engine().connect()
    except OperationalError:
        pytest.skip("PostgreSQL is not reachable")
    transaction = connection.begin()
    with Session(bind=connection, join_transaction_mode="create_savepoint") as db:
        db.add(
            Restaurant(
                id="TEST-R", name="Test", city="Pune", cuisine="Test", description="Test",
                lat=18.5, lng=73.8, rating=4, opens_at=time(10), closes_at=time(23),
                is_open=True, price_band=1,
            )
        )
        db.flush()
        yield db
    transaction.rollback()
    connection.close()


def make_dish(**changes: Any) -> Dish:
    values: dict[str, Any] = {
        "id": "TEST-D", "restaurant_id": "TEST-R", "name": "Test dish", "veg_type": "veg",
        "jain_friendly": False, "spice_level": 0, "allergens": [], "price": 100,
        "prep_minutes": 10, "rating": 4,
    }
    return Dish(**(values | changes))


def test_valid_dish_is_accepted(session: Session) -> None:
    session.add(make_dish(allergens=["peanut", "dairy"]))
    session.flush()


@pytest.mark.parametrize(
    "changes",
    [
        {"allergens": ["peanuts"]},
        {"allergens": None},
        {"veg_type": "vegan"},
        {"veg_type": "egg", "jain_friendly": True},
        {"spice_level": 6},
        {"price": 0},
        {"restaurant_id": "NOPE"},
    ],
)
def test_unsafe_or_invalid_dish_is_rejected(session: Session, changes: dict[str, Any]) -> None:
    session.add(make_dish(**changes))
    with pytest.raises(IntegrityError):
        session.flush()
