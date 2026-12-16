from fastapi import APIRouter, Response, status

from backend.schemas.checklist import ChecklistItemCreate, ChecklistItemResponse, ChecklistItemUpdate
from backend.security import CurrentUser, DbSession
from backend.services import checklist as checklist_service

router = APIRouter(prefix="/api/applications/{application_id}/checklist", tags=["checklist"])


@router.get("", response_model=list[ChecklistItemResponse])
def list_items(application_id: int, user: CurrentUser, db: DbSession) -> list[ChecklistItemResponse]:
    items = checklist_service.list_items(db, user.id, application_id)
    return [ChecklistItemResponse.model_validate(item) for item in items]


@router.post("", response_model=ChecklistItemResponse, status_code=status.HTTP_201_CREATED)
def add_item(
    application_id: int, payload: ChecklistItemCreate, user: CurrentUser, db: DbSession
) -> ChecklistItemResponse:
    item = checklist_service.add_item(db, user.id, application_id, payload)
    return ChecklistItemResponse.model_validate(item)


@router.patch("/{item_id}", response_model=ChecklistItemResponse)
def update_item(
    application_id: int, item_id: int, payload: ChecklistItemUpdate, user: CurrentUser, db: DbSession
) -> ChecklistItemResponse:
    item = checklist_service.update_item(db, user.id, application_id, item_id, payload)
    return ChecklistItemResponse.model_validate(item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(application_id: int, item_id: int, user: CurrentUser, db: DbSession) -> Response:
    checklist_service.delete_item(db, user.id, application_id, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
