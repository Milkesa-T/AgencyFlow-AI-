from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.communication import CommunicationLog
from app.models.follow_up import FollowUpTask
from app.models.lead import Lead, LeadActivity
from app.schemas.communication import DraftEmailRequest
from app.schemas.follow_up import (
    FollowUpCancelRequest,
    FollowUpCreate,
    FollowUpRescheduleRequest,
)
from app.schemas.template import RenderTemplateForLeadRequest
from app.services import communication_service, template_service
from app.services.approval_service import create_approval_for_communication
from app.services.email_drafter import EmailDraftingError


class FollowUpStateError(Exception):
    """Raised when a follow-up cannot be scheduled or triggered in its current state."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def schedule_follow_up(
    db: Session,
    *,
    lead_id: str,
    payload: FollowUpCreate,
) -> FollowUpTask | None:
    """Schedule a follow-up task for an active lead."""
    lead = db.execute(select(Lead).where(Lead.id == lead_id)).scalar_one_or_none()
    if not lead:
        return None

    if lead.status == "disqualified":
        raise FollowUpStateError(
            "Cannot schedule follow-ups for a disqualified lead.",
            status_code=409,
        )

    scheduled_utc = _as_utc(payload.scheduled_for)
    if scheduled_utc <= datetime.now(timezone.utc):
        raise FollowUpStateError(
            "scheduled_for must be in the future.",
            status_code=422,
        )

    if payload.template_id:
        tpl = template_service.get_template(db, payload.template_id)
        if not tpl:
            raise FollowUpStateError("Referenced email template not found.", status_code=404)
        if not tpl.is_active:
            raise FollowUpStateError("Referenced email template is inactive.", status_code=400)

    task = FollowUpTask(
        lead_id=lead.id,
        template_id=payload.template_id,
        sequence_number=payload.sequence_number,
        channel=payload.channel,
        status="scheduled",
        scheduled_for=scheduled_utc,
        note=payload.note,
    )
    db.add(task)
    db.flush()

    db.add(
        LeadActivity(
            lead_id=lead.id,
            event_type="follow_up_scheduled",
            description=(
                f"Follow-up #{payload.sequence_number} ({payload.channel}) scheduled for "
                f"{scheduled_utc.isoformat()}."
            ),
            metadata_json={"follow_up_id": task.id},
        )
    )
    db.commit()
    db.refresh(task)
    return task


def reschedule_follow_up(
    db: Session,
    *,
    follow_up_id: str,
    payload: FollowUpRescheduleRequest,
) -> FollowUpTask | None:
    """Reschedule a scheduled or failed follow-up task to a future timestamp."""
    task = db.execute(
        select(FollowUpTask).where(FollowUpTask.id == follow_up_id)
    ).scalar_one_or_none()
    if not task:
        return None

    if task.status not in ("scheduled", "failed"):
        raise FollowUpStateError(
            f"Follow-up cannot be rescheduled while status is '{task.status}'.",
            status_code=409,
        )

    new_time = _as_utc(payload.scheduled_for)
    if new_time <= datetime.now(timezone.utc):
        raise FollowUpStateError(
            "scheduled_for must be in the future.",
            status_code=422,
        )

    old_time = task.scheduled_for
    task.scheduled_for = new_time
    task.status = "scheduled"
    if payload.note is not None:
        task.note = payload.note

    db.add(
        LeadActivity(
            lead_id=task.lead_id,
            event_type="follow_up_rescheduled",
            description=(
                f"Follow-up #{task.sequence_number} rescheduled from "
                f"{old_time.isoformat()} to {new_time.isoformat()}."
            ),
            metadata_json={"follow_up_id": task.id},
        )
    )
    db.commit()
    db.refresh(task)
    return task


def cancel_follow_up(
    db: Session,
    *,
    follow_up_id: str,
    payload: FollowUpCancelRequest,
) -> FollowUpTask | None:
    """Cancel a pending follow-up task."""
    task = db.execute(
        select(FollowUpTask).where(FollowUpTask.id == follow_up_id)
    ).scalar_one_or_none()
    if not task:
        return None

    if task.status in ("completed", "cancelled"):
        raise FollowUpStateError(
            f"Follow-up is already '{task.status}' and cannot be cancelled.",
            status_code=409,
        )

    task.status = "cancelled"
    task.cancelled_reason = payload.reason

    db.add(
        LeadActivity(
            lead_id=task.lead_id,
            event_type="follow_up_cancelled",
            description=f"Follow-up #{task.sequence_number} cancelled: {payload.reason}",
            metadata_json={"follow_up_id": task.id},
        )
    )
    db.commit()
    db.refresh(task)
    return task


def cancel_scheduled_follow_ups_for_lead(
    db: Session,
    *,
    lead_id: str,
    reason: str,
) -> int:
    """Cancel all remaining scheduled follow-up tasks for a lead (e.g. on disqualification)."""
    tasks = list(
        db.execute(
            select(FollowUpTask).where(
                FollowUpTask.lead_id == lead_id,
                FollowUpTask.status == "scheduled",
            )
        )
        .scalars()
        .all()
    )
    for task in tasks:
        task.status = "cancelled"
        task.cancelled_reason = reason
    if tasks:
        db.add(
            LeadActivity(
                lead_id=lead_id,
                event_type="follow_ups_auto_cancelled",
                description=f"Cancelled {len(tasks)} scheduled follow-up(s): {reason}",
            )
        )
    return len(tasks)


def list_follow_ups(
    db: Session,
    *,
    lead_id: str | None = None,
    status_filter: str | None = None,
) -> list[FollowUpTask]:
    stmt = select(FollowUpTask).order_by(FollowUpTask.scheduled_for.asc())
    if lead_id:
        stmt = stmt.where(FollowUpTask.lead_id == lead_id)
    if status_filter and status_filter != "all":
        stmt = stmt.where(FollowUpTask.status == status_filter)
    return list(db.execute(stmt).scalars().all())


def list_due_follow_ups(db: Session, *, limit: int = 50) -> list[FollowUpTask]:
    """Return scheduled follow-up tasks whose scheduled_for timestamp has arrived."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(FollowUpTask)
        .where(
            FollowUpTask.status == "scheduled",
            FollowUpTask.scheduled_for <= now,
        )
        .order_by(FollowUpTask.scheduled_for.asc())
        .limit(limit)
    )
    return list(db.execute(stmt).scalars().all())


async def trigger_due_follow_up(
    db: Session, follow_up_id: str
) -> FollowUpTask | None:
    """
    Execute a due follow-up by generating a human-approval-gated email draft
    (via template, Gemini, or deterministic fallback) and linking it to the task.
    """
    task = db.execute(
        select(FollowUpTask).where(FollowUpTask.id == follow_up_id)
    ).scalar_one_or_none()
    if not task:
        return None

    if task.status != "scheduled":
        raise FollowUpStateError(
            f"Follow-up cannot be triggered while status is '{task.status}'.",
            status_code=409,
        )

    lead = db.execute(select(Lead).where(Lead.id == task.lead_id)).scalar_one_or_none()
    if not lead or lead.status == "disqualified":
        task.status = "skipped"
        task.cancelled_reason = "Lead missing or disqualified before follow-up execution."
        task.executed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(task)
        return task

    task.status = "processing"
    db.commit()

    communication_id: str | None = None
    if task.template_id:
        rendered, _err = template_service.render_template_for_lead(
            db,
            template_id=task.template_id,
            lead_id=lead.id,
            request=RenderTemplateForLeadRequest(save_as_draft=True),
        )
        if rendered and rendered.communication_id:
            communication_id = rendered.communication_id

    if communication_id is None:
        try:
            comm = await communication_service.create_ai_email_draft(
                db,
                lead.id,
                DraftEmailRequest(
                    tone="friendly",
                    goal=f"Follow-up #{task.sequence_number}: check in and offer a quick discovery call.",
                ),
            )
            if comm:
                communication_id = comm.id
        except EmailDraftingError:
            settings = get_settings()
            fallback_comm = CommunicationLog(
                lead_id=lead.id,
                channel="email",
                direction="outbound",
                status="pending_approval",
                recipient_email=lead.email,
                sender_email=settings.smtp_from,
                subject=f"Checking in on your {lead.service_interest.replace('_', ' ')} enquiry",
                body_text=(
                    f"Hi {lead.name},\n\n"
                    "I wanted to follow up on your recent enquiry and see if you had any questions "
                    "or would like to schedule a brief call this week.\n\n"
                    "Best regards,\nAgencyFlow Team"
                ),
                ai_generated=False,
            )
            db.add(fallback_comm)
            db.flush()
            create_approval_for_communication(db, fallback_comm, requested_by="follow_up_scheduler")
            communication_id = fallback_comm.id

    task.communication_id = communication_id
    task.status = "completed"
    task.executed_at = datetime.now(timezone.utc)
    db.add(
        LeadActivity(
            lead_id=lead.id,
            event_type="follow_up_triggered",
            description=(
                f"Scheduled follow-up #{task.sequence_number} generated a draft "
                "awaiting human approval."
            ),
            metadata_json={
                "follow_up_id": task.id,
                "communication_id": communication_id,
            },
        )
    )
    db.commit()
    db.refresh(task)
    return task


def reschedule_follow_up(
    db: Session,
    *,
    follow_up_id: str,
    payload: FollowUpRescheduleRequest,
) -> FollowUpTask | None:
    """Reschedule a scheduled or failed follow-up task to a future timestamp."""
    task = db.execute(
        select(FollowUpTask).where(FollowUpTask.id == follow_up_id)
    ).scalar_one_or_none()
    if not task:
        return None

    if task.status not in ("scheduled", "failed"):
        raise FollowUpStateError(
            f"Follow-up cannot be rescheduled while status is '{task.status}'.",
            status_code=409,
        )

    new_time = _as_utc(payload.scheduled_for)
    if new_time <= datetime.now(timezone.utc):
        raise FollowUpStateError(
            "scheduled_for must be in the future.",
            status_code=422,
        )

    old_time = task.scheduled_for
    task.scheduled_for = new_time
    task.status = "scheduled"
    if payload.note is not None:
        task.note = payload.note

    db.add(
        LeadActivity(
            lead_id=task.lead_id,
            event_type="follow_up_rescheduled",
            description=(
                f"Follow-up #{task.sequence_number} rescheduled from "
                f"{old_time.isoformat()} to {new_time.isoformat()}."
            ),
            metadata_json={"follow_up_id": task.id},
        )
    )
    db.commit()
    db.refresh(task)
    return task


def cancel_follow_up(
    db: Session,
    *,
    follow_up_id: str,
    payload: FollowUpCancelRequest,
) -> FollowUpTask | None:
    """Cancel a pending follow-up task."""
    task = db.execute(
        select(FollowUpTask).where(FollowUpTask.id == follow_up_id)
    ).scalar_one_or_none()
    if not task:
        return None

    if task.status in ("completed", "cancelled"):
        raise FollowUpStateError(
            f"Follow-up is already '{task.status}' and cannot be cancelled.",
            status_code=409,
        )

    task.status = "cancelled"
    task.cancelled_reason = payload.reason

    db.add(
        LeadActivity(
            lead_id=task.lead_id,
            event_type="follow_up_cancelled",
            description=f"Follow-up #{task.sequence_number} cancelled: {payload.reason}",
            metadata_json={"follow_up_id": task.id},
        )
    )
    db.commit()
    db.refresh(task)
    return task


def cancel_scheduled_follow_ups_for_lead(
    db: Session,
    *,
    lead_id: str,
    reason: str,
) -> int:
    """Cancel all remaining scheduled follow-up tasks for a lead (e.g. on disqualification)."""
    tasks = list(
        db.execute(
            select(FollowUpTask).where(
                FollowUpTask.lead_id == lead_id,
                FollowUpTask.status == "scheduled",
            )
        )
        .scalars()
        .all()
    )
    for task in tasks:
        task.status = "cancelled"
        task.cancelled_reason = reason
    if tasks:
        db.add(
            LeadActivity(
                lead_id=lead_id,
                event_type="follow_ups_auto_cancelled",
                description=f"Cancelled {len(tasks)} scheduled follow-up(s): {reason}",
            )
        )
    return len(tasks)
