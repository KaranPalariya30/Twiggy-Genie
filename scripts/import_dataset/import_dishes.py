from collections import Counter

from sqlalchemy.orm import Session

from commerce_api.models import Dish
from scripts.import_dataset.normalize_dataset import normalize_dish
from scripts.import_dataset.upsert import upsert
from scripts.import_dataset.validate_dataset import DishRecord


def import_dishes(session: Session, records: list[DishRecord]) -> Counter[str]:
    return upsert(session, Dish, [normalize_dish(r) for r in records])
