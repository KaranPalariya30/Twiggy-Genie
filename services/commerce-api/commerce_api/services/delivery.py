"""Delivery ETA = preparation time + distance-based travel time."""

import math
from datetime import UTC, datetime, time, timedelta, timezone

from commerce_api.core.config import get_settings

IST = timezone(timedelta(hours=5, minutes=30))
EARTH_RADIUS_KM = 6371.0


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line (haversine) distance."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((phi2 - phi1) / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def travel_minutes(km: float) -> int:
    settings = get_settings()
    road_km = km * settings.road_distance_factor  # roads are longer than a straight line
    return math.ceil(road_km / settings.delivery_speed_kmph * 60)


def within_hours(now: time, opens_at: time, closes_at: time) -> bool:
    if opens_at <= closes_at:
        return opens_at <= now < closes_at
    return now >= opens_at or now < closes_at  # closes after midnight


def is_accepting_orders(is_open: bool, opens_at: time, closes_at: time) -> bool:
    if not is_open:
        return False
    if not get_settings().enforce_opening_hours:
        return True
    now = datetime.now(UTC).astimezone(IST).time()
    return within_hours(now, opens_at, closes_at)
