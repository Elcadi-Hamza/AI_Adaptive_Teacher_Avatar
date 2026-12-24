from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.firebase_auth import get_current_user

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


class AuthenticatedUserResponse(BaseModel):
    uid: str
    email: str | None = None
    email_verified: bool = False


@router.get("/me", response_model=AuthenticatedUserResponse)
def get_authenticated_user(
    user: dict[str, Any] = Depends(get_current_user),
) -> AuthenticatedUserResponse:
    return AuthenticatedUserResponse(
        uid=user["uid"],
        email=user.get("email"),
        email_verified=user.get("email_verified", False),
    )
