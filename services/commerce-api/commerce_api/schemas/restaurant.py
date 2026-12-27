"""Restaurant descriptions are deliberately absent: they are untrusted free text."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from commerce_api.schemas.profile import CityName


class _DishFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    veg_only: bool = False
    max_price: Decimal | None = Field(default=None, gt=0)
    min_spice: int | None = Field(default=None, ge=0, le=5)
    max_spice: int | None = Field(default=None, ge=0, le=5)
    max_eta: int | None = Field(default=None, gt=0, description="minutes")
    offset: int = Field(default=0, ge=0)


class SearchQuery(_DishFilters):
    city: CityName | None = None
    cuisine: str | None = Field(default=None, max_length=60)
    name: str | None = Field(default=None, max_length=120)
    dish: str | None = Field(default=None, max_length=80)  # words in the dish name
    min_rating: float | None = Field(default=None, ge=0, le=5)
    limit: int = Field(default=10, ge=1, le=20)


class MenuQuery(_DishFilters):
    limit: int = Field(default=15, ge=1, le=30)


class DishSample(BaseModel):
    id: str
    name: str
    price: Decimal
    spice_level: int


class RestaurantResult(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: Decimal
    price_band: int
    eta_minutes: int
    matching_dishes: int
    cheapest_match: Decimal
    dishes: list[DishSample]  # the best few matches, so no menu call is needed


class RestaurantPage(BaseModel):
    total: int
    location_source: str
    results: list[RestaurantResult]


class DishResult(BaseModel):
    id: str
    name: str
    price: Decimal
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: Decimal
    eta_minutes: int | None


class MenuResponse(BaseModel):
    restaurant_id: str
    restaurant_name: str
    orderable: bool
    unavailable_reasons: list[str]
    total: int
    dishes: list[DishResult]
