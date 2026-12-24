import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from commerce_api.api.deps import get_current_user
from commerce_api.db.session import get_db
from commerce_api.models import Order, User
from commerce_api.schemas.order import (
    OrderResponse,
    PlaceOrderRequest,
    PreviewResponse,
    TrackingResponse,
)
from commerce_api.services import order_service

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _http(error: order_service.OrderError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=error.detail)


@router.post("/preview")
def preview(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> PreviewResponse:
    try:
        return order_service.preview_order(db, user)
    except order_service.OrderError as error:
        raise _http(error) from None


@router.get("/confirmations/{confirmation_id}")
def pending(
    confirmation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PreviewResponse:
    try:
        return order_service.pending_confirmation(db, user, confirmation_id)
    except order_service.OrderError as error:
        raise _http(error) from None


@router.post("", status_code=201, response_model=OrderResponse)
def place(
    data: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    try:
        return order_service.place_order(db, user, data.confirmation_id)
    except order_service.OrderError as error:
        raise _http(error) from None


@router.get("", response_model=list[OrderResponse])
def history(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Order]:
    return order_service.list_orders(db, user)


@router.get("/{order_id}", response_model=OrderResponse)
def detail(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    try:
        return order_service.get_order(db, user, order_id)
    except order_service.OrderError as error:
        raise _http(error) from None


@router.get("/{order_id}/tracking")
def track(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrackingResponse:
    try:
        return order_service.tracking(order_service.get_order(db, user, order_id))
    except order_service.OrderError as error:
        raise _http(error) from None


@router.post("/{order_id}/cancel", response_model=OrderResponse)
def cancel(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    try:
        return order_service.cancel_order(db, user, order_id)
    except order_service.OrderError as error:
        raise _http(error) from None
