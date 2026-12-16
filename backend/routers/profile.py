from fastapi import APIRouter, Response, status

from backend.schemas.profile import PasswordChange, ProfileResponse, ProfileUpdate
from backend.security import CurrentUser, DbSession
from backend.services import profile as profile_service

router = APIRouter(prefix="/api/me", tags=["profile"])


@router.get("", response_model=ProfileResponse)
def read_profile(user: CurrentUser) -> ProfileResponse:
    return ProfileResponse.model_validate(user)


@router.patch("", response_model=ProfileResponse)
def update_profile(payload: ProfileUpdate, user: CurrentUser, db: DbSession) -> ProfileResponse:
    return ProfileResponse.model_validate(profile_service.update_profile(db, user, payload))


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: PasswordChange, user: CurrentUser, db: DbSession) -> Response:
    profile_service.change_password(db, user, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
