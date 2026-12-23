"""Order status simulator.

The status is worked out from the time elapsed since the order was placed and is
saved when someone looks at the order, so no background worker is needed.
"""

from datetime import UTC, datetime, timedelta

from commerce_api.core.config import get_settings
from commerce_api.models import Order, OrderEvent

# (status, number of simulator steps after placement)
SCHEDULE = (("ACCEPTED", 1), ("PREPARING", 2), ("OUT_FOR_DELIVERY", 4), ("DELIVERED", 6))
CANCELLABLE = {"PLACED", "ACCEPTED"}  # not once the kitchen has started
FINAL = {"DELIVERED", "CANCELLED"}


def advance(order: Order) -> None:
    """Move the order forward to where it should be now. Never moves backwards."""
    if order.status in FINAL:
        return
    step = timedelta(seconds=get_settings().simulator_step_seconds)
    recorded = {event.status for event in order.events}
    now = datetime.now(UTC)
    for status, steps in SCHEDULE:
        due = order.created_at + steps * step
        if due > now:
            break
        if status not in recorded:
            order.events.append(OrderEvent(status=status, created_at=due))
        order.status = status
