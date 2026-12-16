from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from backend.schemas.interviews import (
    InterviewCreate,
    InterviewResponse,
    InterviewUpdate,
    UpcomingInterviewResponse,
)
from backend.security import CurrentUser, DbSession
from backend.services import interviews as interview_service

router = APIRouter(prefix="/api/applications/{application_id}/interviews", tags=["interviews"])
upcoming_router = APIRouter(prefix="/api/interviews", tags=["interviews"])


@router.get("", response_model=list[InterviewResponse])
def list_interviews(application_id: int, user: CurrentUser, db: DbSession) -> list[InterviewResponse]:
    interviews = interview_service.list_interviews(db, user.id, application_id)
    return [InterviewResponse.model_validate(item) for item in interviews]


@router.post("", response_model=InterviewResponse, status_code=status.HTTP_201_CREATED)
def add_interview(
    application_id: int, payload: InterviewCreate, user: CurrentUser, db: DbSession
) -> InterviewResponse:
    interview = interview_service.add_interview(db, user.id, application_id, payload)
    return InterviewResponse.model_validate(interview)


@router.patch("/{interview_id}", response_model=InterviewResponse)
def update_interview(
    application_id: int, interview_id: int, payload: InterviewUpdate, user: CurrentUser, db: DbSession
) -> InterviewResponse:
    interview = interview_service.update_interview(db, user.id, application_id, interview_id, payload)
    return InterviewResponse.model_validate(interview)


@router.delete("/{interview_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interview(application_id: int, interview_id: int, user: CurrentUser, db: DbSession) -> Response:
    interview_service.delete_interview(db, user.id, application_id, interview_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@upcoming_router.get("/upcoming", response_model=list[UpcomingInterviewResponse])
def upcoming_interviews(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[UpcomingInterviewResponse]:
    rows = interview_service.upcoming_interviews(db, user.id, limit)
    return [UpcomingInterviewResponse(**row) for row in rows]
