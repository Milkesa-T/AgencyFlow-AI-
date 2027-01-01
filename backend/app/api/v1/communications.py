from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.leads import verify_webhook_secret
from app.core.database import get_db
from app.schemas.communication import (
    CommunicationAuditApproval,
    CommunicationAuditEvent,
    CommunicationAuditResponse,
    CommunicationListResponse,
    CommunicationRead,
    DeliveryStatusCallback,
    DraftEmailRequest,
)
from app.services import communication_service
from app.services.communication_service import CommunicationStateError
from app.services.email_drafter import EmailDraftingError

router = APIRouter(prefix="/api/v1", tags=["communications"])


@router.post(
    "/leads/{lead_id}/draft-email",
    response_model=CommunicationRead,
    status_code=status.HTTP_201_CREATED,
)
async def draft_email_for_lead(
    lead_id: str,
    payload: DraftEmailRequest = DraftEmailRequest(),
    db: Session = Depends(get_db),
) -> CommunicationRead:
    """Generate a personalized Gemini email draft for a lead (stored as pending_approval)."""
    try:
        comm = await communication_service.create_ai_email_draft(db, lead_id, payload)
    except EmailDraftingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not comm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    return CommunicationRead.model_validate(comm)


@router.get(
    "/leads/{lead_id}/communications",
    response_model=CommunicationListResponse,
)
def get_lead_communications(
    lead_id: str,
    db: Session = Depends(get_db),
) -> CommunicationListResponse:
    """List all communication logs and drafts for a lead."""
    items = communication_service.list_lead_communications(db, lead_id)
    if items is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    return CommunicationListResponse(
        items=[CommunicationRead.model_validate(item) for item in items],
        total=len(items),
    )


@router.get(
    "/communications",
    response_model=CommunicationListResponse,
)
def list_communications(
    status_filter: str | None = Query(default=None, alias="status"),
    ai_generated: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> CommunicationListResponse:
    """List global communication history with filters and KPI summary counts."""
    items, summary = communication_service.list_all_communications(
        db,
        status_filter=status_filter,
        ai_generated=ai_generated,
        search=search,
    )
    return CommunicationListResponse(
        items=[CommunicationRead.model_validate(item) for item in items],
        total=len(items),
        summary=summary,
    )


@router.get(
    "/communications/{communication_id}/audit",
    response_model=CommunicationAuditResponse,
)
def get_communication_audit(
    communication_id: str,
    db: Session = Depends(get_db),
) -> CommunicationAuditResponse:
    """Return full approval and delivery audit trail for a communication."""
    result = communication_service.get_communication_audit_trail(db, communication_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Communication not found."
        )
    comm, approvals, events = result
    return CommunicationAuditResponse(
        communication=CommunicationRead.model_validate(comm),
        approvals=[CommunicationAuditApproval.model_validate(a) for a in approvals],
        events=[CommunicationAuditEvent.model_validate(e) for e in events],
    )


@router.post(
    "/communications/{communication_id}/send",
    response_model=CommunicationRead,
)
async def send_communication(
    communication_id: str,
    db: Session = Depends(get_db),
) -> CommunicationRead:
    """Send an approved communication through the configured EmailProvider."""
    try:
        comm = await communication_service.send_approved_communication(
            db, communication_id
        )
    except CommunicationStateError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not comm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Communication not found."
        )
    return CommunicationRead.model_validate(comm)


@router.post(
    "/internal/communications/{communication_id}/delivery-status",
    response_model=CommunicationRead,
    dependencies=[Depends(verify_webhook_secret)],
)
def receive_delivery_status(
    communication_id: str,
    payload: DeliveryStatusCallback,
    db: Session = Depends(get_db),
) -> CommunicationRead:
    """Internal webhook callback from n8n reporting final email delivery outcome."""
    comm = communication_service.record_delivery_status(db, communication_id, payload)
    if not comm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Communication not found."
        )
    return CommunicationRead.model_validate(comm)
