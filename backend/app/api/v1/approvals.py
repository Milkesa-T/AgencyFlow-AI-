from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.lead import LeadActivity
from app.schemas.approval import (
    ApprovalDecisionRequest,
    ApprovalListResponse,
    ApprovalRead,
)
from app.services import approval_service
from app.services.approval_service import ApprovalStateError
from app.services.n8n_client import trigger_n8n_approved_email_send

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
async def approve_request(
    approval_id: str,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    db: Session = Depends(get_db),
) -> ApprovalRead:
    """
    Approve a pending request (POST-only to prevent email-scanner GET auto-clicks).
    Optionally applies final edits, then dispatches the approved email to n8n.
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

    comm = approval.communication
    if comm is not None:
        settings = get_settings()
        dispatched = await trigger_n8n_approved_email_send(
            {
                "approval_id": approval.id,
                "communication_id": comm.id,
                "lead_id": comm.lead_id,
                "recipient_email": comm.recipient_email,
                "sender_email": comm.sender_email or settings.smtp_from,
                "subject": comm.subject,
                "body_text": comm.body_text,
                "body_html": comm.body_html,
            }
        )
        if dispatched:
            comm.status = "sending"
            db.add(
                LeadActivity(
                    lead_id=comm.lead_id,
                    event_type="n8n_send_dispatched",
                    description=f"Approved email '{comm.subject}' dispatched to n8n for delivery.",
                    metadata_json={"communication_id": comm.id},
                )
            )
        else:
            db.add(
                LeadActivity(
                    lead_id=comm.lead_id,
                    event_type="n8n_send_webhook_failed",
                    description=(
                        f"n8n was unreachable for approved email '{comm.subject}'. "
                        "Use direct send fallback or retry."
                    ),
                    metadata_json={"communication_id": comm.id},
                )
            )
        db.commit()
        approval = approval_service.get_approval(db, approval.id) or approval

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
