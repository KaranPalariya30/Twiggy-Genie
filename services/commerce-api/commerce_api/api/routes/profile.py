import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from commerce_api.api.deps import get_current_user
from commerce_api.db.session import get_db
from commerce_api.models import Address, User
from commerce_api.schemas.profile import (
    AddressCreate,
    AddressResponse,
    ProfileUpdate,
    UserResponse,
)
from commerce_api.services import profile_service

router = APIRouter(prefix="/api/me", tags=["profile"])


@router.patch("/profile")
def update_profile(
    data: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    return UserResponse.model_validate(profile_service.update_profile(db, user, data))


@router.get("/addresses", response_model=list[AddressResponse])
def list_addresses(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Address]:
    return profile_service.list_addresses(db, user)


@router.post("/addresses", status_code=201, response_model=AddressResponse)
def add_address(
    data: AddressCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Address:
    return profile_service.add_address(db, user, data)


@router.delete("/addresses/{address_id}", status_code=204)
def delete_address(
    address_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    if not profile_service.delete_address(db, user, address_id):
        raise HTTPException(status_code=404, detail="Address not found")
    return Response(status_code=204)
