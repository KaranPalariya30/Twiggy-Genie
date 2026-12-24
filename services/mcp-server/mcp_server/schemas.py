"""Typed tool outputs. Money arrives as exact decimal strings."""

from typing import Literal

from pydantic import BaseModel


class DishSample(BaseModel):
    id: str
    name: str
    price: str
    spice_level: int


class Restaurant(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: str
    price_band: int
    eta_minutes: int
    matching_dishes: int
    cheapest_match: str
    dishes: list[DishSample]


class RestaurantPage(BaseModel):
    total: int
    location_source: str
    results: list[Restaurant]


class Dish(BaseModel):
    id: str
    name: str
    price: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: str
    eta_minutes: int | None


class Menu(BaseModel):
    restaurant_id: str
    restaurant_name: str
    orderable: bool
    unavailable_reasons: list[str]
    total: int
    dishes: list[Dish]


class CartLine(BaseModel):
    dish_id: str
    name: str
    unit_price: str
    quantity: int
    line_total: str
    allergens: list[str]
    problems: list[str]


class Cart(BaseModel):
    version: int
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartLine]
    subtotal: str
    delivery_fee: str
    total: str
    eta_minutes: int | None
    problems: list[str]
    budget: str | None
    over_budget: bool
    needs_extra_confirmation: bool


class Preview(BaseModel):
    confirmation_id: str
    expires_at: str
    delivery_to: str
    cart: Cart
    extra_confirmation_required: bool
    approval_method: Literal["elicitation", "conversation"]
    next_step: str


class OrderLine(BaseModel):
    dish_id: str
    name: str
    unit_price: str
    quantity: int


class Order(BaseModel):
    id: str
    status: str
    restaurant_name: str
    delivery_to: str
    total: str
    eta_minutes: int
    items: list[OrderLine]


class PlaceResult(BaseModel):
    outcome: Literal["placed", "not_approved", "needs_second_approval"]
    message: str
    order: Order | None = None
    confirmation_id: str | None = None  # the new one, for a second approval


class TimelineEntry(BaseModel):
    status: str
    at: str


class Tracking(BaseModel):
    order_id: str
    status: str
    timeline: list[TimelineEntry]
    estimated_delivery_at: str | None
    can_cancel: bool
    simulated: bool
