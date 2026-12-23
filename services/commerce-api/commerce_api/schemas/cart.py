import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from commerce_api.models.commerce import MAX_QUANTITY


class AddItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dish_id: str = Field(min_length=1, max_length=10)
    quantity: int = Field(default=1, ge=1, le=MAX_QUANTITY)
    replace_cart: bool = False  # needed to switch to another restaurant


class UpdateItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(ge=1, le=MAX_QUANTITY)


class CartLine(BaseModel):
    item_id: uuid.UUID
    dish_id: str
    name: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    allergens: list[str]
    problems: list[str]


class CartResponse(BaseModel):
    version: int
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartLine]
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal
    eta_minutes: int | None
    problems: list[str]  # anything that blocks ordering
    budget: Decimal | None
    over_budget: bool
    needs_extra_confirmation: bool
