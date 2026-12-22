from datetime import time
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from commerce_api.db.base import Base, TimestampMixin
from commerce_api.domain import Allergen, VegType


def _sql_list(values: type[VegType] | type[Allergen]) -> str:
    return ", ".join(f"'{item.value}'" for item in values)


class Restaurant(TimestampMixin, Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint("lat BETWEEN -90 AND 90", name="lat_range"),
        CheckConstraint("lng BETWEEN -180 AND 180", name="lng_range"),
        CheckConstraint("rating BETWEEN 0 AND 5", name="rating_range"),
        CheckConstraint("price_band BETWEEN 1 AND 4", name="price_band_range"),
        Index(None, "city", "cuisine"),
    )

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(60))
    cuisine: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text)  # untrusted text
    lat: Mapped[float]
    lng: Mapped[float]
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1))
    opens_at: Mapped[time]
    closes_at: Mapped[time]  # earlier than opens_at means it closes after midnight
    is_open: Mapped[bool]
    price_band: Mapped[int] = mapped_column(SmallInteger)

    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant")


class Dish(TimestampMixin, Base):
    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint(f"veg_type IN ({_sql_list(VegType)})", name="veg_type_valid"),
        CheckConstraint("NOT jain_friendly OR veg_type = 'veg'", name="jain_is_veg"),
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="spice_level_range"),
        CheckConstraint(
            f"allergens <@ ARRAY[{_sql_list(Allergen)}]::text[]", name="allergens_known"
        ),
        CheckConstraint("price > 0", name="price_positive"),
        CheckConstraint("prep_minutes > 0", name="prep_minutes_positive"),
        CheckConstraint("rating BETWEEN 0 AND 5", name="rating_range"),
    )

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    veg_type: Mapped[str] = mapped_column(String(6))
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int] = mapped_column(SmallInteger)
    # No default on purpose: unknown allergens must never silently become "none".
    allergens: Mapped[list[str]] = mapped_column(ARRAY(Text))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    prep_minutes: Mapped[int] = mapped_column(SmallInteger)
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1))

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")
