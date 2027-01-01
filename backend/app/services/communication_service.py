from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.approval import Approval
from app.models.communication import CommunicationLog
from app.models.lead import Lead, LeadActivity
from app.schemas.communication import DeliveryStatusCallback, DraftEmailRequest
from app.services.approval_service import create_approval_for_communication
from app.services.email_drafter import generate_personalized_email_draft
from app.services.email_provider import EmailProvider, get_email_provider


class CommunicationStateError(Exception):
    """Raised when a communication cannot be sent in its current state."""

    def __init__(self, message: str, status_code: int = 409) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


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


def list_all_communications(
    db: Session,
    *,
    status_filter: str | None = None,
    ai_generated: bool | None = None,
    search: str | None = None,
) -> tuple[list[CommunicationLog], dict[str, int]]:
    """List communications across all leads with filters and KPI summary counts."""
    stmt = select(CommunicationLog).order_by(CommunicationLog.created_at.desc())

    if status_filter and status_filter != "all":
        stmt = stmt.where(CommunicationLog.status == status_filter)
    if ai_generated is not None:
        stmt = stmt.where(CommunicationLog.ai_generated.is_(ai_generated))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            CommunicationLog.recipient_email.ilike(pattern)
            | CommunicationLog.subject.ilike(pattern)
            | CommunicationLog.body_text.ilike(pattern)
        )

    items = list(db.execute(stmt).scalars().all())

    total_all = db.execute(select(func.count(CommunicationLog.id))).scalar_one()
    sent_count = db.execute(
        select(func.count(CommunicationLog.id)).where(CommunicationLog.status == "sent")
    ).scalar_one()
    pending_count = db.execute(
        select(func.count(CommunicationLog.id)).where(
            CommunicationLog.status == "pending_approval"
        )
    ).scalar_one()
    failed_count = db.execute(
        select(func.count(CommunicationLog.id)).where(CommunicationLog.status == "failed")
    ).scalar_one()

    summary = {
        "total": total_all,
        "sent": sent_count,
        "pending_approval": pending_count,
        "failed": failed_count,
    }
    return items, summary


def get_communication_audit_trail(
    db: Session, communication_id: str
) -> tuple[CommunicationLog, list[Approval], list[LeadActivity]] | None:
    """Fetch a communication along with its approval history and lead audit events."""
    comm = db.execute(
        select(CommunicationLog)
        .options(selectinload(CommunicationLog.approvals))
        .where(CommunicationLog.id == communication_id)
    ).scalar_one_or_none()
    if not comm:
        return None

    all_events = list(
        db.execute(
            select(LeadActivity)
            .where(LeadActivity.lead_id == comm.lead_id)
            .order_by(LeadActivity.created_at.desc())
        )
        .scalars()
        .all()
    )
    related_events = [
        ev
        for ev in all_events
        if ev.metadata_json and ev.metadata_json.get("communication_id") == comm.id
    ]
    return comm, list(comm.approvals), related_events


def record_delivery_status(
    db: Session,
    communication_id: str,
    callback: DeliveryStatusCallback,
) -> CommunicationLog | None:
    """Update CommunicationLog delivery status reported by n8n."""
    comm = db.execute(
        select(CommunicationLog).where(CommunicationLog.id == communication_id)
    ).scalar_one_or_none()
    if not comm:
        return None

    if callback.status == "sent":
        comm.status = "sent"
        comm.provider_message_id = callback.provider_message_id
        comm.sent_at = datetime.now(timezone.utc)
        comm.error_message = None
        db.add(
            LeadActivity(
                lead_id=comm.lead_id,
                event_type="email_sent",
                description=f"n8n delivered approved email '{comm.subject}' to {comm.recipient_email}.",
                metadata_json={
                    "communication_id": comm.id,
                    "provider_message_id": callback.provider_message_id,
                    "via": "n8n",
                },
            )
        )
    else:
        comm.status = "failed"
        comm.error_message = callback.error_message or "n8n email delivery failed"
        db.add(
            LeadActivity(
                lead_id=comm.lead_id,
                event_type="email_send_failed",
                description=f"n8n failed to deliver '{comm.subject}': {comm.error_message}",
                metadata_json={"communication_id": comm.id, "via": "n8n"},
            )
        )

    db.commit()
    db.refresh(comm)
    return comm


def list_all_communications(
    db: Session,
    *,
    status_filter: str | None = None,
    ai_generated: bool | None = None,
    search: str | None = None,
) -> tuple[list[CommunicationLog], dict[str, int]]:
    """List communications across all leads with filters and KPI summary counts."""
    stmt = select(CommunicationLog).order_by(CommunicationLog.created_at.desc())

    if status_filter and status_filter != "all":
        stmt = stmt.where(CommunicationLog.status == status_filter)
    if ai_generated is not None:
        stmt = stmt.where(CommunicationLog.ai_generated.is_(ai_generated))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            CommunicationLog.recipient_email.ilike(pattern)
            | CommunicationLog.subject.ilike(pattern)
            | CommunicationLog.body_text.ilike(pattern)
        )

    items = list(db.execute(stmt).scalars().all())

    total_all = db.execute(select(func.count(CommunicationLog.id))).scalar_one()
    sent_count = db.execute(
        select(func.count(CommunicationLog.id)).where(CommunicationLog.status == "sent")
    ).scalar_one()
    pending_count = db.execute(
        select(func.count(CommunicationLog.id)).where(
            CommunicationLog.status == "pending_approval"
        )
    ).scalar_one()
    failed_count = db.execute(
        select(func.count(CommunicationLog.id)).where(CommunicationLog.status == "failed")
    ).scalar_one()

    summary = {
        "total": total_all,
        "sent": sent_count,
        "pending_approval": pending_count,
        "failed": failed_count,
    }
    return items, summary


def get_communication_audit_trail(
    db: Session, communication_id: str
) -> tuple[CommunicationLog, list[Approval], list[LeadActivity]] | None:
    """Fetch a communication along with its approval history and lead audit events."""
    comm = db.execute(
        select(CommunicationLog)
        .options(selectinload(CommunicationLog.approvals))
        .where(CommunicationLog.id == communication_id)
    ).scalar_one_or_none()
    if not comm:
        return None

    all_events = list(
        db.execute(
            select(LeadActivity)
            .where(LeadActivity.lead_id == comm.lead_id)
            .order_by(LeadActivity.created_at.desc())
        )
        .scalars()
        .all()
    )
    related_events = [
        ev
        for ev in all_events
        if ev.metadata_json and ev.metadata_json.get("communication_id") == comm.id
    ]
    return comm, list(comm.approvals), related_events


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


async def send_approved_communication(
    db: Session,
    communication_id: str,
    *,
    provider: EmailProvider | None = None,
) -> CommunicationLog | None:
    """
    Send an approved (or previously failed) communication via the configured EmailProvider.

    Strictly blocks sending drafts that have not been human-approved.
    """
    comm = db.execute(
        select(CommunicationLog).where(CommunicationLog.id == communication_id)
    ).scalar_one_or_none()
    if not comm:
        return None

    if comm.status not in ("approved", "failed"):
        raise CommunicationStateError(
            f"Communication cannot be sent while status is '{comm.status}'. Human approval is required first.",
            status_code=409,
        )

    settings = get_settings()
    sender = comm.sender_email or settings.smtp_from
    comm.status = "sending"
    comm.error_message = None
    db.commit()

    active_provider = provider or get_email_provider()
    result = await active_provider.send_email(
        to_email=comm.recipient_email,
        from_email=sender,
        subject=comm.subject,
        body_text=comm.body_text,
        body_html=comm.body_html,
    )

    if result.success:
        comm.status = "sent"
        comm.provider_message_id = result.provider_message_id
        comm.sent_at = datetime.now(timezone.utc)
        comm.error_message = None
        db.add(
            LeadActivity(
                lead_id=comm.lead_id,
                event_type="email_sent",
                description=f"Approved email '{comm.subject}' sent to {comm.recipient_email}.",
                metadata_json={
                    "communication_id": comm.id,
                    "provider_message_id": result.provider_message_id,
                },
            )
        )
    else:
        comm.status = "failed"
        comm.error_message = result.error_message or "Unknown email delivery error"
        db.add(
            LeadActivity(
                lead_id=comm.lead_id,
                event_type="email_send_failed",
                description=f"Failed to send approved email '{comm.subject}': {comm.error_message}",
                metadata_json={"communication_id": comm.id},
            )
        )

    db.commit()
    db.refresh(comm)
    return comm


def list_all_communications(
    db: Session,
    *,
    status_filter: str | None = None,
    ai_generated: bool | None = None,
    search: str | None = None,
) -> tuple[list[CommunicationLog], dict[str, int]]:
    """List communications across all leads with filters and KPI summary counts."""
    stmt = select(CommunicationLog).order_by(CommunicationLog.created_at.desc())

    if status_filter and status_filter != "all":
        stmt = stmt.where(CommunicationLog.status == status_filter)
    if ai_generated is not None:
        stmt = stmt.where(CommunicationLog.ai_generated.is_(ai_generated))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            CommunicationLog.recipient_email.ilike(pattern)
            | CommunicationLog.subject.ilike(pattern)
            | CommunicationLog.body_text.ilike(pattern)
        )

    items = list(db.execute(stmt).scalars().all())

    total_all = db.execute(select(func.count(CommunicationLog.id))).scalar_one()
    sent_count = db.execute(
        select(func.count(CommunicationLog.id)).where(CommunicationLog.status == "sent")
    ).scalar_one()
    pending_count = db.execute(
        select(func.count(CommunicationLog.id)).where(
            CommunicationLog.status == "pending_approval"
        )
    ).scalar_one()
    failed_count = db.execute(
        select(func.count(CommunicationLog.id)).where(CommunicationLog.status == "failed")
    ).scalar_one()

    summary = {
        "total": total_all,
        "sent": sent_count,
        "pending_approval": pending_count,
        "failed": failed_count,
    }
    return items, summary


def get_communication_audit_trail(
    db: Session, communication_id: str
) -> tuple[CommunicationLog, list[Approval], list[LeadActivity]] | None:
    """Fetch a communication along with its approval history and lead audit events."""
    comm = db.execute(
        select(CommunicationLog)
        .options(selectinload(CommunicationLog.approvals))
        .where(CommunicationLog.id == communication_id)
    ).scalar_one_or_none()
    if not comm:
        return None

    all_events = list(
        db.execute(
            select(LeadActivity)
            .where(LeadActivity.lead_id == comm.lead_id)
            .order_by(LeadActivity.created_at.desc())
        )
        .scalars()
        .all()
    )
    related_events = [
        ev
        for ev in all_events
        if ev.metadata_json and ev.metadata_json.get("communication_id") == comm.id
    ]
    return comm, list(comm.approvals), related_events


def record_delivery_status(
    db: Session,
    communication_id: str,
    callback: DeliveryStatusCallback,
) -> CommunicationLog | None:
    """Update CommunicationLog delivery status reported by n8n."""
    comm = db.execute(
        select(CommunicationLog).where(CommunicationLog.id == communication_id)
    ).scalar_one_or_none()
    if not comm:
        return None

    if callback.status == "sent":
        comm.status = "sent"
        comm.provider_message_id = callback.provider_message_id
        comm.sent_at = datetime.now(timezone.utc)
        comm.error_message = None
        db.add(
            LeadActivity(
                lead_id=comm.lead_id,
                event_type="email_sent",
                description=f"n8n delivered approved email '{comm.subject}' to {comm.recipient_email}.",
                metadata_json={
                    "communication_id": comm.id,
                    "provider_message_id": callback.provider_message_id,
                    "via": "n8n",
                },
            )
        )
    else:
        comm.status = "failed"
        comm.error_message = callback.error_message or "n8n email delivery failed"
        db.add(
            LeadActivity(
                lead_id=comm.lead_id,
                event_type="email_send_failed",
                description=f"n8n failed to deliver '{comm.subject}': {comm.error_message}",
                metadata_json={"communication_id": comm.id, "via": "n8n"},
            )
        )

    db.commit()
    db.refresh(comm)
    return comm


def list_all_communications(
    db: Session,
    *,
    status_filter: str | None = None,
    ai_generated: bool | None = None,
    search: str | None = None,
) -> tuple[list[CommunicationLog], dict[str, int]]:
    """List communications across all leads with filters and KPI summary counts."""
    stmt = select(CommunicationLog).order_by(CommunicationLog.created_at.desc())

    if status_filter and status_filter != "all":
        stmt = stmt.where(CommunicationLog.status == status_filter)
    if ai_generated is not None:
        stmt = stmt.where(CommunicationLog.ai_generated.is_(ai_generated))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            CommunicationLog.recipient_email.ilike(pattern)
            | CommunicationLog.subject.ilike(pattern)
            | CommunicationLog.body_text.ilike(pattern)
        )

    items = list(db.execute(stmt).scalars().all())

    total_all = db.execute(select(func.count(CommunicationLog.id))).scalar_one()
    sent_count = db.execute(
        select(func.count(CommunicationLog.id)).where(CommunicationLog.status == "sent")
    ).scalar_one()
    pending_count = db.execute(
        select(func.count(CommunicationLog.id)).where(
            CommunicationLog.status == "pending_approval"
        )
    ).scalar_one()
    failed_count = db.execute(
        select(func.count(CommunicationLog.id)).where(CommunicationLog.status == "failed")
    ).scalar_one()

    summary = {
        "total": total_all,
        "sent": sent_count,
        "pending_approval": pending_count,
        "failed": failed_count,
    }
    return items, summary


def get_communication_audit_trail(
    db: Session, communication_id: str
) -> tuple[CommunicationLog, list[Approval], list[LeadActivity]] | None:
    """Fetch a communication along with its approval history and lead audit events."""
    comm = db.execute(
        select(CommunicationLog)
        .options(selectinload(CommunicationLog.approvals))
        .where(CommunicationLog.id == communication_id)
    ).scalar_one_or_none()
    if not comm:
        return None

    all_events = list(
        db.execute(
            select(LeadActivity)
            .where(LeadActivity.lead_id == comm.lead_id)
            .order_by(LeadActivity.created_at.desc())
        )
        .scalars()
        .all()
    )
    related_events = [
        ev
        for ev in all_events
        if ev.metadata_json and ev.metadata_json.get("communication_id") == comm.id
    ]
    return comm, list(comm.approvals), related_events
