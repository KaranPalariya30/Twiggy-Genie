"""Cart rules. Every dish is re-checked here, whatever the caller claims."""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from commerce_api.core.config import get_settings
from commerce_api.models import Cart, CartItem, Dish, Restaurant, User
from commerce_api.models.commerce import MAX_QUANTITY
from commerce_api.policies import violations
from commerce_api.schemas.cart import AddItemRequest, CartLine, CartResponse
from commerce_api.services.catalog_service import delivery_check


class CartError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _locked_cart(db: Session, user: User) -> Cart:
    """Create the cart if needed and lock it, so parallel changes run one at a time."""
    db.execute(
        insert(Cart)
        .values(id=uuid.uuid4(), user_id=user.id, version=0)
        .on_conflict_do_nothing(index_elements=[Cart.user_id])
    )
    query = select(Cart).where(Cart.user_id == user.id).with_for_update()
    return db.scalars(query.execution_options(populate_existing=True)).one()


def _check_dish(db: Session, user: User, dish: Dish) -> None:
    problems = violations(dish, user.profile)
    if problems:
        raise CartError(422, f"{dish.name}: {'; '.join(problems)}")
    restaurant = db.get_one(Restaurant, dish.restaurant_id)
    reasons, _ = delivery_check(db, user, restaurant)
    if reasons:
        raise CartError(409, "; ".join(reasons))


def _find_item(cart: Cart, item_id: uuid.UUID) -> CartItem:
    # Only this user's cart is searched, so other people's items do not exist here.
    for item in cart.items:
        if item.id == item_id:
            return item
    raise CartError(404, "Cart item not found")


def _save(db: Session, user: User, cart: Cart) -> CartResponse:
    if not cart.items:
        cart.restaurant_id = None
    cart.version += 1
    db.commit()
    return view_cart(db, user)


def add_item(db: Session, user: User, data: AddItemRequest) -> CartResponse:
    dish = db.get(Dish, data.dish_id)
    if dish is None:
        raise CartError(404, "Dish not found")
    _check_dish(db, user, dish)

    cart = _locked_cart(db, user)
    if cart.items and cart.restaurant_id != dish.restaurant_id:
        if not data.replace_cart:
            raise CartError(
                409, "Cart has items from another restaurant. Set replace_cart to replace them."
            )
        cart.items.clear()
        db.flush()

    existing = next((item for item in cart.items if item.dish_id == dish.id), None)
    if existing:
        if existing.quantity + data.quantity > MAX_QUANTITY:
            raise CartError(422, f"At most {MAX_QUANTITY} of one dish")
        existing.quantity += data.quantity
    else:
        cart.items.append(CartItem(dish=dish, quantity=data.quantity))
    cart.restaurant_id = dish.restaurant_id
    return _save(db, user, cart)


def update_item(db: Session, user: User, item_id: uuid.UUID, quantity: int) -> CartResponse:
    cart = _locked_cart(db, user)
    item = _find_item(cart, item_id)
    if quantity > item.quantity:
        _check_dish(db, user, item.dish)
    item.quantity = quantity
    return _save(db, user, cart)


def remove_item(db: Session, user: User, item_id: uuid.UUID) -> CartResponse:
    cart = _locked_cart(db, user)
    cart.items.remove(_find_item(cart, item_id))
    return _save(db, user, cart)


def clear_cart(db: Session, user: User) -> CartResponse:
    cart = _locked_cart(db, user)
    cart.items.clear()
    return _save(db, user, cart)


def view_cart(db: Session, user: User) -> CartResponse:
    """Prices and rules are read fresh each time; nothing is trusted from earlier."""
    settings = get_settings()
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    items = cart.items if cart else []
    restaurant = db.get(Restaurant, cart.restaurant_id) if cart and items else None

    problems: list[str] = []
    travel: int | None = None
    if restaurant:
        problems, travel = delivery_check(db, user, restaurant)

    lines: list[CartLine] = []
    for item in items:
        issues = violations(item.dish, user.profile)
        problems += [f"{item.dish.name}: {issue}" for issue in issues]
        lines.append(
            CartLine(
                item_id=item.id,
                dish_id=item.dish_id,
                name=item.dish.name,
                unit_price=item.dish.price,
                quantity=item.quantity,
                line_total=item.dish.price * item.quantity,
                allergens=item.dish.allergens,
                problems=issues,
            )
        )

    subtotal = sum((line.line_total for line in lines), Decimal("0"))
    fee = settings.delivery_fee if lines else Decimal("0")
    total = subtotal + fee
    budget = user.profile.budget
    return CartResponse(
        version=cart.version if cart else 0,
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        items=lines,
        subtotal=subtotal,
        delivery_fee=fee,
        total=total,
        eta_minutes=(
            max(item.dish.prep_minutes for item in items) + travel
            if items and travel is not None
            else None
        ),
        problems=problems,
        budget=budget,
        over_budget=budget is not None and total > budget,
        needs_extra_confirmation=total > settings.extra_confirmation_above,
    )
