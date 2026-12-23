import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from commerce_api.models import Address, User
from commerce_api.schemas.profile import AddressCreate, ProfileUpdate


def update_profile(db: Session, user: User, data: ProfileUpdate) -> User:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user.profile, field, value)
    db.commit()
    return user


def list_addresses(db: Session, user: User) -> list[Address]:
    query = select(Address).where(Address.user_id == user.id).order_by(Address.created_at)
    return list(db.scalars(query))


def add_address(db: Session, user: User, data: AddressCreate) -> Address:
    is_default = data.is_default or not list_addresses(db, user)
    if is_default:
        db.execute(update(Address).where(Address.user_id == user.id).values(is_default=False))
    address = Address(user_id=user.id, **(data.model_dump() | {"is_default": is_default}))
    db.add(address)
    db.commit()
    return address


def delete_address(db: Session, user: User, address_id: uuid.UUID) -> bool:
    # Filtering by owner means another user's address looks exactly like a missing one.
    address = db.scalar(
        select(Address).where(Address.id == address_id, Address.user_id == user.id)
    )
    if address is None:
        return False
    db.delete(address)
    db.commit()
    return True
