from collections.abc import Iterator
from datetime import time
from typing import Any

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from commerce_api.db.session import get_engine
from scripts.import_dataset.import_dishes import import_dishes
from scripts.import_dataset.import_restaurants import import_restaurants
from scripts.import_dataset.normalize_dataset import normalize_restaurant
from scripts.import_dataset.validate_dataset import validate

RESTAURANT: dict[str, Any] = {
    "id": "TEST-R", "name": "Test", "city": "Pune", "cuisine": "Test", "description": "Test",
    "lat": 18.5, "lng": 73.8, "rating": 4.1, "open_hours": "18:00-02:00", "is_open": True,
    "price_band": 1,
}
DISH: dict[str, Any] = {
    "id": "TEST-D", "restaurant_id": "TEST-R", "name": "Test dish", "veg_type": "veg",
    "jain_friendly": False, "spice_level": 0, "allergens": ["peanuts"], "price": 99,
    "prep_minutes": 10, "rating": 4.2,
}


@pytest.fixture
def session() -> Iterator[Session]:
    try:
        connection = get_engine().connect()
    except OperationalError:
        pytest.skip("PostgreSQL is not reachable")
    transaction = connection.begin()
    with Session(bind=connection, join_transaction_mode="create_savepoint") as db:
        yield db
    transaction.rollback()
    connection.close()


def test_allergen_spelling_and_overnight_hours_are_normalized() -> None:
    restaurants, dishes, errors = validate([RESTAURANT], [DISH])

    assert errors == []
    assert dishes[0].allergens == ["peanut"]
    assert normalize_restaurant(restaurants[0])["closes_at"] == time(2)


@pytest.mark.parametrize(
    "dish",
    [
        {**DISH, "allergens": ["mystery"]},
        {key: value for key, value in DISH.items() if key != "allergens"},
        {**DISH, "restaurant_id": "NOPE"},
        {**DISH, "spice_level": "2"},
    ],
)
def test_bad_dish_is_reported(dish: dict[str, Any]) -> None:
    assert validate([RESTAURANT], [dish])[2]


def test_duplicate_id_is_reported() -> None:
    errors = validate([RESTAURANT], [DISH, DISH])[2]

    assert any("duplicate id" in error for error in errors)


def test_second_import_changes_nothing(session: Session) -> None:
    restaurants, dishes, _ = validate([RESTAURANT], [DISH])

    first = import_restaurants(session, restaurants) + import_dishes(session, dishes)
    session.expire_all()
    second = import_restaurants(session, restaurants) + import_dishes(session, dishes)

    assert first["inserted"] == 2
    assert second["unchanged"] == 2
    assert second["inserted"] == second["updated"] == 0
