from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from commerce_api.api.deps import get_current_user
from commerce_api.db.session import get_db
from commerce_api.models import User
from commerce_api.schemas.restaurant import MenuQuery, MenuResponse, RestaurantPage, SearchQuery
from commerce_api.services import catalog_service

router = APIRouter(prefix="/api/restaurants", tags=["catalogue"])
CITY_NEEDED = "City is required: add it to your profile or pass ?city="


@router.get("")
def search(
    query: Annotated[SearchQuery, Query()],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RestaurantPage:
    try:
        return catalog_service.search_restaurants(db, user, query)
    except catalog_service.CityRequired:
        raise HTTPException(status_code=422, detail=CITY_NEEDED) from None


@router.get("/{restaurant_id}/menu")
def menu(
    restaurant_id: str,
    query: Annotated[MenuQuery, Query()],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MenuResponse:
    try:
        return catalog_service.get_menu(db, user, restaurant_id, query)
    except catalog_service.RestaurantNotFound:
        raise HTTPException(status_code=404, detail="Restaurant not found") from None
