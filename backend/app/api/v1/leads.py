import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.schemas.lead import (
    LeadAnalysisCallback,
    LeadCreate,
    LeadCreateResponse,
    LeadDetailRead,
    LeadListResponse,
    LeadRead,
    LeadStatusUpdate,
)
from app.services import lead_service

router = APIRouter(prefix="/api/v1", tags=["leads"])


def verify_webhook_secret(
    x_webhook_secret: str | None = Header(default=None, alias="X-Webhook-Secret"),
) -> None:
    settings = get_settings()
    if not x_webhook_secret or not hmac.compare_digest(
        x_webhook_secret, settings.webhook_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing webhook secret.",
        )


@router.post(
    "/leads",
    response_model=LeadCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
) -> LeadCreateResponse:
    """Public endpoint to submit a customer enquiry."""
    lead, is_duplicate = await lead_service.create_or_get_lead(db, payload)
    message = (
        "Duplicate enquiry detected; returning existing lead record."
        if is_duplicate
        else "Enquiry received successfully. Our team will review it shortly."
    )
    return LeadCreateResponse(
        lead=LeadRead.model_validate(lead),
        duplicate=is_duplicate,
        message=message,
    )


@router.get("/leads", response_model=LeadListResponse)
def list_leads(
    category: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> LeadListResponse:
    """CRM endpoint to list and filter leads."""
    items, total, summary = lead_service.list_leads(
        db, category=category, status_filter=status_filter, search=search
    )
    return LeadListResponse(
        items=[LeadRead.model_validate(item) for item in items],
        total=total,
        summary=summary,
    )


@router.get("/leads/{lead_id}", response_model=LeadDetailRead)
def get_lead(lead_id: str, db: Session = Depends(get_db)) -> LeadDetailRead:
    """CRM endpoint to retrieve a single lead with AI analysis and activity trail."""
    lead = lead_service.get_lead_detail(db, lead_id)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    return LeadDetailRead.model_validate(lead)


@router.patch("/leads/{lead_id}/status", response_model=LeadRead)
def patch_lead_status(
    lead_id: str,
    payload: LeadStatusUpdate,
    db: Session = Depends(get_db),
) -> LeadRead:
    """Update a lead's qualification status."""
    lead = lead_service.update_lead_status(db, lead_id, payload.status)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    return LeadRead.model_validate(lead)


@router.post(
    "/internal/leads/{lead_id}/analysis",
    response_model=LeadRead,
    dependencies=[Depends(verify_webhook_secret)],
)
def receive_ai_analysis(
    lead_id: str,
    payload: LeadAnalysisCallback,
    db: Session = Depends(get_db),
) -> LeadRead:
    """Internal webhook callback from n8n with validated Gemini extraction."""
    lead = lead_service.apply_ai_analysis(db, lead_id, payload)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    return LeadRead.model_validate(lead)
