from datetime import time

import pytest

from commerce_api.services.delivery import distance_km, travel_minutes, within_hours


def test_distance_and_travel_time() -> None:
    one_degree = distance_km(18.0, 73.0, 19.0, 73.0)

    assert 110 < one_degree < 112
    assert travel_minutes(0) == 0
    assert travel_minutes(5) > travel_minutes(2)


@pytest.mark.parametrize(
    ("now", "expected"),
    [(time(19), True), (time(1), True), (time(2), False), (time(12), False)],
)
def test_overnight_hours(now: time, expected: bool) -> None:
    assert within_hours(now, time(18), time(2)) is expected
