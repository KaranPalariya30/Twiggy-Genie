import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from commerce_api.db.base import Base, TimestampMixin
from commerce_api.domain import Allergen, Diet

_DIETS = ", ".join(f"'{d.value}'" for d in Diet)
_ALLERGENS = ", ".join(f"'{a.value}'" for a in Allergen)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))  # None: cannot log in

    profile: Mapped["UserProfile"] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserProfile(TimestampMixin, Base):
    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint(f"diet IN ({_DIETS})", name="diet_valid"),
        CheckConstraint(f"allergens <@ ARRAY[{_ALLERGENS}]::text[]", name="allergens_known"),
        CheckConstraint("budget > 0", name="budget_positive"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    diet: Mapped[str] = mapped_column(String(10))
    allergens: Mapped[list[str]] = mapped_column(ARRAY(Text))
    city: Mapped[str | None] = mapped_column(String(60))
    budget: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))

    user: Mapped[User] = relationship(back_populates="profile")
