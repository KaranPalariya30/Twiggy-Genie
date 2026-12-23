import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from commerce_api.schemas.cart import CartResponse


class PreviewResponse(BaseModel):
    confirmation_id: uuid.UUID
    expires_at: datetime
    delivery_to: str
    cart: CartResponse
    extra_confirmation_required: bool


class PlaceOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_id: uuid.UUID


class OrderLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dish_id: str
    name: str
    unit_price: Decimal
    quantity: int


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    restaurant_id: str
    restaurant_name: str
    delivery_to: str
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal
    eta_minutes: int
    created_at: datetime
    items: list[OrderLine]


class TimelineEntry(BaseModel):
    status: str
    at: datetime


class TrackingResponse(BaseModel):
    order_id: uuid.UUID
    status: str
    timeline: list[TimelineEntry]
    estimated_delivery_at: datetime | None  # None once cancelled
    can_cancel: bool
    simulated: bool = True
