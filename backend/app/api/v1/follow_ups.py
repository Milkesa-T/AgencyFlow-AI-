from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.leads import verify_webhook_secret
from app.core.database import get_db
from app.schemas.follow_up import (
    FollowUpCancelRequest,
    FollowUpCreate,
    FollowUpListResponse,
    FollowUpRead,
    FollowUpRescheduleRequest,
)
from app.services import follow_up_service
from app.services.follow_up_service import FollowUpStateError

router = APIRouter(prefix="/api/v1", tags=["follow-ups"])


@router.post(
    "/leads/{lead_id}/follow-ups",
    response_model=FollowUpRead,
    status_code=status.HTTP_201_CREATED,
)
def schedule_lead_follow_up(
    lead_id: str,
    payload: FollowUpCreate,
    db: Session = Depends(get_db),
) -> FollowUpRead:
    """Schedule a follow-up task for a lead."""
    try:
        task = follow_up_service.schedule_follow_up(
            db, lead_id=lead_id, payload=payload
        )
    except FollowUpStateError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found."
        )
    return FollowUpRead.model_validate(task)


@router.get("/leads/{lead_id}/follow-ups", response_model=FollowUpListResponse)
def list_lead_follow_ups(
    lead_id: str,
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> FollowUpListResponse:
    items = follow_up_service.list_follow_ups(
        db, lead_id=lead_id, status_filter=status_filter
    )
    return FollowUpListResponse(
        items=[FollowUpRead.model_validate(item) for item in items],
        total=len(items),
    )


@router.get("/follow-ups", response_model=FollowUpListResponse)
def list_all_follow_ups(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> FollowUpListResponse:
    items = follow_up_service.list_follow_ups(db, status_filter=status_filter)
    return FollowUpListResponse(
        items=[FollowUpRead.model_validate(item) for item in items],
        total=len(items),
    )


@router.get(
    "/internal/follow-ups/due",
    response_model=FollowUpListResponse,
    dependencies=[Depends(verify_webhook_secret)],
)
def get_due_follow_ups(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> FollowUpListResponse:
    """Internal endpoint polled by n8n to fetch due follow-up tasks."""
    items = follow_up_service.list_due_follow_ups(db, limit=limit)
    return FollowUpListResponse(
        items=[FollowUpRead.model_validate(item) for item in items],
        total=len(items),
    )


@router.post(
    "/internal/follow-ups/{follow_up_id}/trigger",
    response_model=FollowUpRead,
    dependencies=[Depends(verify_webhook_secret)],
)
async def trigger_due_follow_up(
    follow_up_id: str,
    db: Session = Depends(get_db),
) -> FollowUpRead:
    """Internal endpoint called by n8n to execute a due follow-up into an approval draft."""
    try:
        task = await follow_up_service.trigger_due_follow_up(db, follow_up_id)
    except FollowUpStateError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up task not found."
        )
    return FollowUpRead.model_validate(task)


@router.patch(
    "/follow-ups/{follow_up_id}/reschedule",
    response_model=FollowUpRead,
)
def reschedule_follow_up(
    follow_up_id: str,
    payload: FollowUpRescheduleRequest,
    db: Session = Depends(get_db),
) -> FollowUpRead:
    """Reschedule a scheduled or failed follow-up task."""
    try:
        task = follow_up_service.reschedule_follow_up(
            db, follow_up_id=follow_up_id, payload=payload
        )
    except FollowUpStateError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up task not found."
        )
    return FollowUpRead.model_validate(task)


@router.post(
    "/follow-ups/{follow_up_id}/cancel",
    response_model=FollowUpRead,
)
def cancel_follow_up(
    follow_up_id: str,
    payload: FollowUpCancelRequest = FollowUpCancelRequest(),
    db: Session = Depends(get_db),
) -> FollowUpRead:
    """Cancel a scheduled follow-up task."""
    try:
        task = follow_up_service.cancel_follow_up(
            db, follow_up_id=follow_up_id, payload=payload
        )
    except FollowUpStateError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up task not found."
        )
    return FollowUpRead.model_validate(task)
