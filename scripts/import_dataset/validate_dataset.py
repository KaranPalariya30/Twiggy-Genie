"""Check every record before anything is written to the database."""

from collections import Counter
from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from commerce_api.domain import VegType, normalize_allergen

HOURS_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$"


class _Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    id: str = Field(min_length=1, max_length=10)
    name: str = Field(min_length=1)
    rating: float = Field(ge=0, le=5)


class RestaurantRecord(_Record):
    city: str = Field(min_length=1)
    cuisine: str = Field(min_length=1)
    description: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    open_hours: str = Field(pattern=HOURS_PATTERN)
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class DishRecord(_Record):
    restaurant_id: str
    veg_type: str
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str]  # required: a missing list is an error, not "no allergens"
    price: float = Field(gt=0)
    prep_minutes: int = Field(gt=0)

    @field_validator("veg_type")
    @classmethod
    def known_veg_type(cls, value: str) -> str:
        return VegType(value).value

    @field_validator("allergens")
    @classmethod
    def known_allergens(cls, values: list[str]) -> list[str]:
        return sorted({normalize_allergen(value).value for value in values})

    @model_validator(mode="after")
    def jain_must_be_veg(self) -> "DishRecord":
        if self.jain_friendly and self.veg_type != VegType.VEG:
            raise ValueError("jain_friendly dish must be veg")
        return self


RecordT = TypeVar("RecordT", bound=_Record)


def _validate(
    model: type[RecordT], rows: list[dict[str, Any]], errors: list[str]
) -> list[RecordT]:
    valid: list[RecordT] = []
    for index, row in enumerate(rows):
        label = f"{model.__name__} {row.get('id', f'row {index}') if isinstance(row, dict) else index}"
        try:
            valid.append(model.model_validate(row))
        except ValidationError as exc:
            for error in exc.errors():
                field = ".".join(str(part) for part in error["loc"]) or "record"
                errors.append(f"{label}: {field}: {error['msg']}")
    duplicates = [key for key, count in Counter(r.id for r in valid).items() if count > 1]
    errors.extend(f"{model.__name__} {key}: duplicate id" for key in duplicates)
    return valid


def validate(
    restaurant_rows: list[dict[str, Any]], dish_rows: list[dict[str, Any]]
) -> tuple[list[RestaurantRecord], list[DishRecord], list[str]]:
    errors: list[str] = []
    restaurants = _validate(RestaurantRecord, restaurant_rows, errors)
    dishes = _validate(DishRecord, dish_rows, errors)
    known = {r.id for r in restaurants}
    errors.extend(
        f"DishRecord {d.id}: unknown restaurant {d.restaurant_id}"
        for d in dishes
        if d.restaurant_id not in known
    )
    return restaurants, dishes, errors
