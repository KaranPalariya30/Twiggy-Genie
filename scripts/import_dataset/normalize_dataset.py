"""Turn validated records into database column values."""

from datetime import time
from decimal import Decimal
from typing import Any

from scripts.import_dataset.validate_dataset import DishRecord, RestaurantRecord


def normalize_restaurant(record: RestaurantRecord) -> dict[str, Any]:
    values = record.model_dump(exclude={"open_hours"})
    opens, closes = record.open_hours.split("-")
    values["opens_at"] = time.fromisoformat(opens)
    values["closes_at"] = time.fromisoformat(closes)
    values["rating"] = Decimal(str(record.rating))
    return values


def normalize_dish(record: DishRecord) -> dict[str, Any]:
    values = record.model_dump()
    values["rating"] = Decimal(str(record.rating))
    values["price"] = Decimal(str(record.price))
    return values
