"""Import every model here so Alembic can discover its table."""

from commerce_api.models.catalog import Dish, Restaurant

from commerce_api.models.commerce import (
    Cart,
    CartItem,
    Order,
    OrderConfirmation,
    OrderEvent,
    OrderItem,
)
from commerce_api.models.user import Address, User, UserProfile

__all__ = ["Address", "Cart", "CartItem", "Order", "OrderConfirmation", "OrderEvent", "OrderItem", "Dish", "Restaurant", "User", "UserProfile"]
