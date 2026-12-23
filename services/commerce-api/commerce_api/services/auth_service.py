import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from commerce_api.core.security import DUMMY_HASH, hash_password, verify_password
from commerce_api.models import User, UserProfile
from commerce_api.schemas.profile import EvalTokenRequest, RegisterRequest


class EmailAlreadyRegistered(Exception):
    pass


def register_user(db: Session, data: RegisterRequest) -> User:
    user = User(
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        profile=UserProfile(
            diet=data.diet.value,
            allergens=data.allergens,
            city=data.city,
            budget=data.budget,
        ),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "uq_users_email" in str(exc.orig):
            raise EmailAlreadyRegistered from None
        raise
    return user


def create_eval_user(db: Session, data: EvalTokenRequest) -> User:
    """A fresh, password-less user for one test run. It cannot use /auth/login."""
    user = User(
        email=f"eval-{uuid.uuid4().hex}@eval.example.com",
        password_hash=None,
        profile=UserProfile(
            diet=data.diet.value,
            allergens=data.allergens,
            city=data.city,
            budget=data.budget,
        ),
    )
    db.add(user)
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email.lower()))
    stored = user.password_hash if user and user.password_hash else DUMMY_HASH
    matches = verify_password(password, stored)
    return user if matches and user and user.password_hash else None
