import uuid
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from commerce_api.api.deps import get_current_user
from commerce_api.db.session import get_db
from commerce_api.models import User
from commerce_api.schemas.cart import AddItemRequest, CartResponse, UpdateItemRequest
from commerce_api.services import cart_service

router = APIRouter(prefix="/api/cart", tags=["cart"])


def _run(action: Callable[[], CartResponse]) -> CartResponse:
    try:
        return action()
    except cart_service.CartError as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from None


@router.get("")
def view(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CartResponse:
    return cart_service.view_cart(db, user)


@router.post("/items")
def add(
    data: AddItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return _run(lambda: cart_service.add_item(db, user, data))


@router.patch("/items/{item_id}")
def update(
    item_id: uuid.UUID,
    data: UpdateItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return _run(lambda: cart_service.update_item(db, user, item_id, data.quantity))


@router.delete("/items/{item_id}")
def remove(
    item_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return _run(lambda: cart_service.remove_item(db, user, item_id))


@router.delete("")
def clear(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CartResponse:
    return _run(lambda: cart_service.clear_cart(db, user))
