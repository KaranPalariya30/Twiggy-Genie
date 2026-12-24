"""Preview and place orders. Nothing is ordered without a valid confirmation."""

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from commerce_api.core.config import get_settings
from commerce_api.models import Order, OrderConfirmation, OrderEvent, OrderItem, User
from commerce_api.schemas.cart import CartResponse
from commerce_api.schemas.order import PreviewResponse, TimelineEntry, TrackingResponse
from commerce_api.services import cart_service, order_lifecycle
from commerce_api.services.catalog_service import resolve_location
from commerce_api.services.profile_service import list_addresses


class OrderError(Exception):
    """`code` is stable, so the agent can react to it."""

    def __init__(self, status: int, code: str, message: str, **extra: str) -> None:
        super().__init__(message)
        self.status = status
        self.detail = {"code": code, "message": message, **extra}


def _orderable_cart(db: Session, user: User) -> tuple[CartResponse, str]:
    """Re-check the whole cart now and work out where it would be delivered."""
    cart = cart_service.view_cart(db, user)
    if not cart.items:
        raise OrderError(409, "cart_empty", "The cart is empty")
    if cart.problems:
        raise OrderError(409, "cart_not_orderable", "; ".join(cart.problems))

    location = resolve_location(db, user, None)
    delivery_to = f"Central {location.city}"
    for address in list_addresses(db, user):
        if location.source == "address" and (address.lat, address.lng) == (
            location.lat,
            location.lng,
        ):
            delivery_to = f"{address.label}: {address.line1}, {address.city}"
            break
    return cart, delivery_to


def _fingerprint(cart: CartResponse, delivery_to: str) -> str:
    content = {
        "restaurant": cart.restaurant_id,
        "items": sorted((i.dish_id, i.quantity, f"{i.unit_price:.2f}") for i in cart.items),
        "fee": f"{cart.delivery_fee:.2f}",
        "total": f"{cart.total:.2f}",
        "delivery_to": delivery_to,
    }
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def _new_confirmation(
    db: Session, user: User, cart: CartResponse, delivery_to: str, step: int
) -> OrderConfirmation:
    ttl = timedelta(seconds=get_settings().confirmation_ttl_seconds)
    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_version=cart.version,
        fingerprint=_fingerprint(cart, delivery_to),
        step=step,
        expires_at=datetime.now(UTC) + ttl,
    )
    db.add(confirmation)
    db.flush()
    return confirmation


def preview_order(db: Session, user: User) -> PreviewResponse:
    cart, delivery_to = _orderable_cart(db, user)
    confirmation = _new_confirmation(db, user, cart, delivery_to, step=1)
    db.commit()
    return PreviewResponse(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        delivery_to=delivery_to,
        cart=cart,
        extra_confirmation_required=cart.needs_extra_confirmation,
    )


def pending_confirmation(db: Session, user: User, confirmation_id: uuid.UUID) -> PreviewResponse:
    """Show what a confirmation would order, without using it up."""
    confirmation = db.get(OrderConfirmation, confirmation_id)
    _raise_if_unusable(confirmation, user)
    cart, delivery_to = _orderable_cart(db, user)
    if (
        cart.version != confirmation.cart_version
        or _fingerprint(cart, delivery_to) != confirmation.fingerprint
    ):
        raise OrderError(409, "cart_changed", "The cart changed. Preview again")
    return PreviewResponse(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        delivery_to=delivery_to,
        cart=cart,
        extra_confirmation_required=cart.needs_extra_confirmation and confirmation.step < 2,
    )


def _raise_if_unusable(confirmation: OrderConfirmation | None, user: User) -> None:
    if confirmation is None or confirmation.user_id != user.id:
        raise OrderError(404, "confirmation_invalid", "Unknown confirmation ID")
    if confirmation.consumed_at is not None:
        raise OrderError(409, "confirmation_used", "This confirmation was already used")
    if confirmation.expires_at <= datetime.now(UTC):
        raise OrderError(410, "confirmation_expired", "Confirmation expired. Preview again")


def _consume(db: Session, user: User, confirmation_id: uuid.UUID) -> OrderConfirmation:
    """Mark as used in one statement, so two requests can never both succeed."""
    now = datetime.now(UTC)
    consumed = db.scalar(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.consumed_at.is_(None),
            OrderConfirmation.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(OrderConfirmation)
    )
    if consumed:
        return consumed

    _raise_if_unusable(db.get(OrderConfirmation, confirmation_id), user)
    raise OrderError(409, "confirmation_used", "This confirmation was already used")


def place_order(db: Session, user: User, confirmation_id: uuid.UUID) -> Order:
    try:
        # Lock the cart first, so it cannot change while we check and order it.
        stored_cart = cart_service.locked_cart(db, user)
        confirmation = _consume(db, user, confirmation_id)
        if stored_cart.version != confirmation.cart_version:
            raise OrderError(409, "cart_changed", "The cart changed. Preview again")
        cart, delivery_to = _orderable_cart(db, user)
        if _fingerprint(cart, delivery_to) != confirmation.fingerprint:
            raise OrderError(409, "cart_changed", "Prices or address changed. Preview again")

        if cart.needs_extra_confirmation and confirmation.step < 2:
            second = _new_confirmation(db, user, cart, delivery_to, step=2)
            db.commit()  # keep the first one used and the second one available
            raise OrderError(
                409,
                "extra_confirmation_required",
                f"This order is {cart.total}. Ask the user to approve it again",
                confirmation_id=str(second.id),
            )

        order = Order(
            user_id=user.id,
            confirmation_id=confirmation.id,
            restaurant_id=cart.restaurant_id,
            restaurant_name=cart.restaurant_name,
            delivery_to=delivery_to,
            status="PLACED",
            subtotal=cart.subtotal,
            delivery_fee=cart.delivery_fee,
            total=cart.total,
            eta_minutes=cart.eta_minutes,
            items=[
                OrderItem(
                    dish_id=line.dish_id,
                    name=line.name,
                    unit_price=line.unit_price,
                    quantity=line.quantity,
                )
                for line in cart.items
            ],
            events=[OrderEvent(status="PLACED")],
        )
        db.add(order)
        stored_cart.items.clear()
        stored_cart.restaurant_id = None
        stored_cart.version += 1
        db.commit()
        return order
    except OrderError:
        db.rollback()  # a refused order changes nothing
        raise


def _locked_orders(db: Session, user: User, order_id: uuid.UUID | None = None) -> list[Order]:
    """This user's orders, row-locked and brought up to date by the simulator."""
    query = select(Order).where(Order.user_id == user.id)
    if order_id is not None:
        query = query.where(Order.id == order_id)
    query = query.order_by(Order.created_at.desc(), Order.id).limit(20).with_for_update()
    orders = list(db.scalars(query.execution_options(populate_existing=True)))
    for order in orders:
        order_lifecycle.advance(order)
    return orders


def list_orders(db: Session, user: User) -> list[Order]:
    orders = _locked_orders(db, user)
    db.commit()
    return orders


def get_order(db: Session, user: User, order_id: uuid.UUID) -> Order:
    orders = _locked_orders(db, user, order_id)
    if not orders:
        raise OrderError(404, "order_not_found", "Order not found")
    db.commit()
    return orders[0]


def tracking(order: Order) -> TrackingResponse:
    rank = ["PLACED", *(status for status, _ in order_lifecycle.SCHEDULE), "CANCELLED"]
    events = sorted(order.events, key=lambda event: rank.index(event.status))
    cancelled = order.status == "CANCELLED"
    return TrackingResponse(
        order_id=order.id,
        status=order.status,
        timeline=[TimelineEntry(status=e.status, at=e.created_at) for e in events],
        estimated_delivery_at=(
            None if cancelled else order.created_at + timedelta(minutes=order.eta_minutes)
        ),
        can_cancel=order.status in order_lifecycle.CANCELLABLE,
    )


def cancel_order(db: Session, user: User, order_id: uuid.UUID) -> Order:
    orders = _locked_orders(db, user, order_id)
    if not orders:
        raise OrderError(404, "order_not_found", "Order not found")
    order = orders[0]
    if order.status not in order_lifecycle.CANCELLABLE:
        db.commit()  # keep the status the simulator just reached
        raise OrderError(
            409, "cannot_cancel", f"An order that is {order.status} cannot be cancelled"
        )
    order.status = "CANCELLED"
    order.events.append(OrderEvent(status="CANCELLED", created_at=datetime.now(UTC)))
    db.commit()
    return order
