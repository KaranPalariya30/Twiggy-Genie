from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from commerce_api.core.config import get_settings
from commerce_api.core.security import create_access_token
from commerce_api.db.session import get_db
from commerce_api.schemas.profile import EvalTokenRequest, EvalTokenResponse
from commerce_api.services import auth_service

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


def require_eval_enabled() -> None:
    if not get_settings().eval_endpoint_enabled:
        raise HTTPException(status_code=404, detail="Not Found")


@router.post("/token", dependencies=[Depends(require_eval_enabled)])
def create_eval_token(
    data: EvalTokenRequest, db: Session = Depends(get_db)
) -> EvalTokenResponse:
    user = auth_service.create_eval_user(db, data)
    return EvalTokenResponse(token=create_access_token(user.id))
