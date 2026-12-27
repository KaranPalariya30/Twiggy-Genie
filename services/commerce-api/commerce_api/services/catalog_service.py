from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from commerce_api.models import Address, Dish, Restaurant, User
from commerce_api.policies import allowed_dish_conditions
from commerce_api.schemas.restaurant import (
    DishResult,
    DishSample,
    MenuQuery,
    MenuResponse,
    RestaurantPage,
    RestaurantResult,
    SearchQuery,
)
from commerce_api.services.delivery import distance_km, is_accepting_orders, travel_minutes


class CityRequired(Exception):
    pass


class RestaurantNotFound(Exception):
    pass


@dataclass(frozen=True)
class Location:
    city: str
    lat: float
    lng: float
    source: str  # "address" or "city_centre"


def resolve_location(db: Session, user: User, city: str | None) -> Location | None:
    """Where to deliver: a saved address with coordinates, else the middle of the city."""
    query = select(Address).where(Address.user_id == user.id, Address.lat.is_not(None))
    if city:
        query = query.where(Address.city == city)
    address = db.scalar(query.order_by(Address.is_default.desc(), Address.created_at).limit(1))
    if address and (city or not user.profile.city or address.city == user.profile.city):
        return Location(address.city, address.lat, address.lng, "address")

    wanted = city or user.profile.city
    if not wanted:
        raise CityRequired
    lat, lng = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(Restaurant.city == wanted)
    ).one()
    return None if lat is None else Location(wanted, lat, lng, "city_centre")


def delivery_check(
    db: Session, user: User, restaurant: Restaurant
) -> tuple[list[str], int | None]:
    """Why this restaurant cannot take the user's order, and the travel time to it."""
    location = resolve_location(db, user, None if user.profile.city else restaurant.city)
    reasons: list[str] = []
    if not is_accepting_orders(restaurant.is_open, restaurant.opens_at, restaurant.closes_at):
        reasons.append("restaurant is closed")
    if location is None or location.city != restaurant.city:
        reasons.append("restaurant does not deliver to your city")
        return reasons, None
    km = distance_km(location.lat, location.lng, restaurant.lat, restaurant.lng)
    return reasons, travel_minutes(km)


def _dish_filters(user: User, query: SearchQuery | MenuQuery) -> list[ColumnElement[bool]]:
    # The profile rules always apply. Request filters can only narrow them.
    filters = [allowed_dish_conditions(user.profile)]
    if query.veg_only:
        filters.append(Dish.veg_type == "veg")
    if query.max_price is not None:
        filters.append(Dish.price <= query.max_price)
    if query.min_spice is not None:
        filters.append(Dish.spice_level >= query.min_spice)
    if query.max_spice is not None:
        filters.append(Dish.spice_level <= query.max_spice)
    return filters


def _samples(matching: list[Dish], count: int = 3) -> list[DishSample]:
    """The best-rated matches, skipping repeats of the same dish name."""
    chosen: dict[str, Dish] = {}
    for dish in matching:
        chosen.setdefault(dish.name.split(" (")[0], dish)
    return [
        DishSample(id=d.id, name=d.name, price=d.price, spice_level=d.spice_level)
        for d in list(chosen.values())[:count]
    ]


def search_restaurants(db: Session, user: User, query: SearchQuery) -> RestaurantPage:
    location = resolve_location(db, user, user.profile.city or query.city)  # own city only
    if location is None:
        return RestaurantPage(total=0, location_source="city_centre", results=[])

    statement = select(Restaurant).where(Restaurant.city == location.city)
    if query.cuisine:
        statement = statement.where(  # "dessert" should find "Desserts"
            func.lower(Restaurant.cuisine).in_([query.cuisine.lower(), f"{query.cuisine.lower()}s"])
        )
    if query.name:
        statement = statement.where(Restaurant.name.icontains(query.name, autoescape=True))
    if query.min_rating is not None:
        statement = statement.where(Restaurant.rating >= query.min_rating)
    restaurants = [
        r
        for r in db.scalars(statement)
        if is_accepting_orders(r.is_open, r.opens_at, r.closes_at)
    ]

    dish_filters = _dish_filters(user, query)
    if query.dish:
        dish_filters.append(Dish.name.icontains(query.dish, autoescape=True))
    dishes: defaultdict[str, list[Dish]] = defaultdict(list)
    statement = (
        select(Dish)
        .where(Dish.restaurant_id.in_([r.id for r in restaurants]), *dish_filters)
        .order_by(Dish.rating.desc(), Dish.price, Dish.id)
    )
    for dish in db.scalars(statement):
        dishes[dish.restaurant_id].append(dish)

    results: list[RestaurantResult] = []
    for r in restaurants:
        travel = travel_minutes(distance_km(location.lat, location.lng, r.lat, r.lng))
        matching = [
            d
            for d in dishes[r.id]
            if query.max_eta is None or d.prep_minutes + travel <= query.max_eta
        ]
        if not matching:
            continue
        results.append(
            RestaurantResult(
                id=r.id,
                name=r.name,
                city=r.city,
                cuisine=r.cuisine,
                rating=r.rating,
                price_band=r.price_band,
                eta_minutes=min(d.prep_minutes for d in matching) + travel,
                matching_dishes=len(matching),
                cheapest_match=min(d.price for d in matching),
                dishes=_samples(matching),
            )
        )
    results.sort(key=lambda item: (-item.rating, item.eta_minutes, item.id))
    page = results[query.offset : query.offset + query.limit]
    return RestaurantPage(total=len(results), location_source=location.source, results=page)


def get_menu(db: Session, user: User, restaurant_id: str, query: MenuQuery) -> MenuResponse:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise RestaurantNotFound
    reasons, travel = delivery_check(db, user, restaurant)

    filters = _dish_filters(user, query)
    if query.max_eta is not None:
        filters.append(Dish.prep_minutes <= query.max_eta - (travel or 0))
    dishes = db.scalars(
        select(Dish)
        .where(Dish.restaurant_id == restaurant_id, *filters)
        .order_by(Dish.rating.desc(), Dish.price, Dish.id)
    ).all()

    return MenuResponse(
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        orderable=not reasons,
        unavailable_reasons=reasons,
        total=len(dishes),
        dishes=[
            DishResult(
                id=d.id,
                name=d.name,
                price=d.price,
                veg_type=d.veg_type,
                jain_friendly=d.jain_friendly,
                spice_level=d.spice_level,
                allergens=d.allergens,
                rating=d.rating,
                eta_minutes=None if travel is None else d.prep_minutes + travel,
            )
            for d in dishes[query.offset : query.offset + query.limit]
        ],
    )
