"""Import every model here so Alembic can discover its table."""

from commerce_api.models.catalog import Dish, Restaurant

from commerce_api.models.user import Address, User, UserProfile

__all__ = ["Address", "Dish", "Restaurant", "User", "UserProfile"]
