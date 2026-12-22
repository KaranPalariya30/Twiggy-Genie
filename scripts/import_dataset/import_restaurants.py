from collections import Counter

from sqlalchemy.orm import Session

from commerce_api.models import Restaurant
from scripts.import_dataset.normalize_dataset import normalize_restaurant
from scripts.import_dataset.upsert import upsert
from scripts.import_dataset.validate_dataset import RestaurantRecord


def import_restaurants(session: Session, records: list[RestaurantRecord]) -> Counter[str]:
    return upsert(session, Restaurant, [normalize_restaurant(r) for r in records])
