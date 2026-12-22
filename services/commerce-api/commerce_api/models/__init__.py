"""Import every model here so Alembic can discover its table."""

from commerce_api.models.catalog import Dish, Restaurant

__all__ = ["Dish", "Restaurant"]
