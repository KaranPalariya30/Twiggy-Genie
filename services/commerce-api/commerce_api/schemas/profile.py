from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from commerce_api.domain import Diet, normalize_allergen


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    diet: Diet  # no default: we never guess a preference
    allergens: list[str]  # required: send [] to declare none
    city: str | None = Field(default=None, max_length=60)
    budget: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)

    @field_validator("allergens")
    @classmethod
    def known_allergens(cls, values: list[str]) -> list[str]:
        return sorted({normalize_allergen(value).value for value in values})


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
