from fastapi import APIRouter

from backend.schemas.analytics import AnalyticsResponse
from backend.security import CurrentUser, DbSession
from backend.services import analytics as analytics_service

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("", response_model=AnalyticsResponse)
def get_analytics(user: CurrentUser, db: DbSession) -> AnalyticsResponse:
    return AnalyticsResponse.model_validate(analytics_service.build_analytics(db, user.id))
