from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.communication import CommunicationLog
from app.models.lead import Lead, LeadActivity
from app.schemas.communication import DraftEmailRequest
from app.services.approval_service import create_approval_for_communication
from app.services.email_drafter import generate_personalized_email_draft


async def create_ai_email_draft(
    db: Session,
    lead_id: str,
    request: DraftEmailRequest,
) -> CommunicationLog | None:
    """Generate a Gemini email draft for a lead and save it as pending_approval."""
    lead = db.execute(
        select(Lead).options(selectinload(Lead.analysis)).where(Lead.id == lead_id)
    ).scalar_one_or_none()
    if not lead:
        return None

    draft_output, model_name = await generate_personalized_email_draft(
        lead,
        tone=request.tone,
        goal=request.goal,
    )

    settings = get_settings()
    comm = CommunicationLog(
        lead_id=lead.id,
        channel="email",
        direction="outbound",
        status="pending_approval",
        recipient_email=lead.email,
        sender_email=settings.smtp_from,
        subject=draft_output.subject,
        body_text=draft_output.body_text,
        ai_generated=True,
        ai_model=model_name,
    )
    db.add(comm)
    db.flush()
    create_approval_for_communication(db, comm, requested_by="ai_drafter")

    db.add(
        LeadActivity(
            lead_id=lead.id,
            event_type="ai_email_drafted",
            description=f"Gemini drafted a {request.tone} email ('{draft_output.subject}'), awaiting human approval.",
            metadata_json={"communication_id": comm.id, "ai_model": model_name},
        )
    )
    db.commit()
    db.refresh(comm)
    return comm


def list_lead_communications(db: Session, lead_id: str) -> list[CommunicationLog] | None:
    """Return all communication logs for a lead, or None if the lead does not exist."""
    lead_exists = db.execute(select(Lead.id).where(Lead.id == lead_id)).scalar_one_or_none()
    if not lead_exists:
        return None

    stmt = (
        select(CommunicationLog)
        .where(CommunicationLog.lead_id == lead_id)
        .order_by(CommunicationLog.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())
