from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from commerce_api.api.deps import get_current_user
from commerce_api.core.security import create_access_token
from commerce_api.db.session import get_db
from commerce_api.models import User
from commerce_api.schemas.profile import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from commerce_api.services import auth_service

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/auth/register", status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        user = auth_service.register_user(db, data)
    except auth_service.EmailAlreadyRegistered:
        raise HTTPException(status_code=409, detail="Email already registered") from None
    return TokenResponse(access_token=create_access_token(user.id))


@router.post("/auth/login")
def login(data: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = auth_service.authenticate(db, data.email, data.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me")
def me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)
