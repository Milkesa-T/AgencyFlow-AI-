from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.approval import (
    ApprovalDecisionRequest,
    ApprovalListResponse,
    ApprovalRead,
)
from app.services import approval_service
from app.services.approval_service import ApprovalStateError

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])


@router.get("", response_model=ApprovalListResponse)
def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    entity_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ApprovalListResponse:
    """List approval requests with optional status and entity_type filters."""
    items = approval_service.list_approvals(
        db, status_filter=status_filter, entity_type=entity_type
    )
    return ApprovalListResponse(
        items=[ApprovalRead.model_validate(item) for item in items],
        total=len(items),
    )


@router.get("/{approval_id}", response_model=ApprovalRead)
def get_approval(approval_id: str, db: Session = Depends(get_db)) -> ApprovalRead:
    """Fetch a single approval request and its communication preview."""
    approval = approval_service.get_approval(db, approval_id)
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found."
        )
    return ApprovalRead.model_validate(approval)


@router.post("/{approval_id}/approve", response_model=ApprovalRead)
def approve_request(
    approval_id: str,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    db: Session = Depends(get_db),
) -> ApprovalRead:
    """
    Approve a pending request (POST-only to prevent email-scanner GET auto-clicks).
    Optionally applies final edits to the communication subject/body.
    """
    try:
        approval = approval_service.decide_approval(
            db, approval_id=approval_id, decision="approved", payload=payload
        )
    except ApprovalStateError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found."
        )
    return ApprovalRead.model_validate(approval)


@router.post("/{approval_id}/reject", response_model=ApprovalRead)
def reject_request(
    approval_id: str,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    db: Session = Depends(get_db),
) -> ApprovalRead:
    """Reject a pending approval request (POST-only)."""
    try:
        approval = approval_service.decide_approval(
            db, approval_id=approval_id, decision="rejected", payload=payload
        )
    except ApprovalStateError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found."
        )
    return ApprovalRead.model_validate(approval)
