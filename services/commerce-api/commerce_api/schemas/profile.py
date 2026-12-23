import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    model_validator,
)

from commerce_api.domain import Diet, normalize_allergen, normalize_city


def _allergens(values: list[str]) -> list[str]:
    return sorted({normalize_allergen(value).value for value in values})


def _city(value: str) -> str:
    return normalize_city(value).value


Allergens = Annotated[list[str], AfterValidator(_allergens)]
CityName = Annotated[str, AfterValidator(_city)]
Budget = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]


class EvalTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diet: Diet  # no default: we never guess a preference
    allergens: Allergens  # required: send [] to declare none
    city: CityName
    budget: Budget | None = None


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    diet: Diet
    allergens: Allergens
    city: CityName | None = None
    budget: Budget | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    diet: Diet
    allergens: list[str]
    city: str | None
    budget: Decimal | None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    profile: ProfileResponse


class ProfileUpdate(BaseModel):
    """Only the fields that are sent get changed."""

    model_config = ConfigDict(extra="forbid")

    diet: Diet | None = None
    allergens: Allergens | None = None
    city: CityName | None = None
    budget: Budget | None = None

    @model_validator(mode="after")
    def safety_fields_cannot_be_null(self) -> "ProfileUpdate":
        for name in ("diet", "allergens"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class AddressCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    label: str = Field(min_length=1, max_length=40)
    line1: str = Field(min_length=1, max_length=200)
    city: CityName
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    is_default: bool = False

    @model_validator(mode="after")
    def coordinates_come_together(self) -> "AddressCreate":
        if (self.lat is None) != (self.lng is None):
            raise ValueError("send both lat and lng, or neither")
        return self


class AddressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    line1: str
    city: str
    lat: float | None
    lng: float | None
    is_default: bool


class EvalTokenResponse(BaseModel):
    token: str
