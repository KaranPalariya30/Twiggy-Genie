import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Text, text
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


class Address(TimestampMixin, Base):
    __tablename__ = "addresses"
    __table_args__ = (
        CheckConstraint("(lat IS NULL) = (lng IS NULL)", name="lat_lng_together"),
        CheckConstraint("lat BETWEEN -90 AND 90", name="lat_range"),
        CheckConstraint("lng BETWEEN -180 AND 180", name="lng_range"),
        # At most one default address per user, enforced by the database.
        Index(
            "uq_addresses_one_default",
            "user_id",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str] = mapped_column(String(40))
    line1: Mapped[str] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(60))
    lat: Mapped[float | None]
    lng: Mapped[float | None]
    is_default: Mapped[bool]
