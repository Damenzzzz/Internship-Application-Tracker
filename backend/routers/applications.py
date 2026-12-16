from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from backend.schemas.applications import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationSort,
    ApplicationStatus,
    ApplicationUpdate,
    HistoryResponse,
    NextMoveResponse,
    StatusChange,
)
from backend.security import CurrentUser, DbSession
from backend.services import advice as advice_service
from backend.services import applications as application_service

router = APIRouter(prefix="/api/applications", tags=["applications"])


@router.get("", response_model=list[ApplicationResponse])
def list_applications(
    user: CurrentUser,
    db: DbSession,
    status_filter: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(alias="q", max_length=120)] = None,
    sort: ApplicationSort = "deadline",
) -> list[ApplicationResponse]:
    applications = application_service.list_applications(
        db, user.id, status_filter, (search or "").strip() or None, sort
    )
    return [ApplicationResponse.model_validate(item) for item in applications]


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreate,
    user: CurrentUser,
    db: DbSession,
) -> ApplicationResponse:
    application = application_service.create_application(db, user.id, payload)
    return ApplicationResponse.model_validate(application)


@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(
    application_id: int,
    user: CurrentUser,
    db: DbSession,
) -> ApplicationResponse:
    application = application_service.get_application(db, user.id, application_id)
    return ApplicationResponse.model_validate(application)


@router.patch("/{application_id}", response_model=ApplicationResponse)
def update_application(
    application_id: int,
    payload: ApplicationUpdate,
    user: CurrentUser,
    db: DbSession,
) -> ApplicationResponse:
    application = application_service.update_application(db, user.id, application_id, payload)
    return ApplicationResponse.model_validate(application)


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    application_id: int,
    user: CurrentUser,
    db: DbSession,
) -> Response:
    application_service.delete_application(db, user.id, application_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
def change_status(
    application_id: int,
    payload: StatusChange,
    user: CurrentUser,
    db: DbSession,
) -> ApplicationResponse:
    application = application_service.change_status(db, user.id, application_id, payload.status)
    return ApplicationResponse.model_validate(application)


@router.get("/{application_id}/history", response_model=list[HistoryResponse])
def get_history(
    application_id: int,
    user: CurrentUser,
    db: DbSession,
) -> list[HistoryResponse]:
    history = application_service.list_history(db, user.id, application_id)
    return [HistoryResponse.model_validate(item) for item in history]


@router.post("/{application_id}/next-move", response_model=NextMoveResponse)
def next_move(
    application_id: int,
    user: CurrentUser,
    db: DbSession,
) -> NextMoveResponse:
    application = application_service.get_application(db, user.id, application_id)
    status_value = application.status
    deadline = application.deadline
    db.close()
    advice = advice_service.next_move(status_value, deadline)
    return NextMoveResponse(advice=advice.text, source=advice.source)
