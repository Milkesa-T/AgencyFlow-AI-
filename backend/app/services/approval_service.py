import hashlib
import secrets
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.approval import Approval
from app.models.communication import CommunicationLog
from app.models.lead import LeadActivity
from app.schemas.approval import ApprovalDecisionRequest


class ApprovalStateError(Exception):
    """Raised when an approval cannot be decided due to state or expiry."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def generate_token_hash() -> str:
    """Generate a cryptographically random token and return its SHA-256 hex digest."""
    raw_token = secrets.token_urlsafe(32)
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_approval_for_communication(
    db: Session,
    comm: CommunicationLog,
    *,
    requested_by: str = "system",
) -> Approval:
    """Create a pending Approval record for a communication draft."""
    approval = Approval(
        entity_type="communication",
        entity_id=comm.id,
        communication_id=comm.id,
        status="pending",
        token_hash=generate_token_hash(),
        requested_by=requested_by,
    )
    db.add(approval)
    return approval


def list_approvals(
    db: Session,
    *,
    status_filter: str | None = None,
    entity_type: str | None = None,
) -> list[Approval]:
    stmt = (
        select(Approval)
        .options(selectinload(Approval.communication))
        .order_by(Approval.created_at.desc())
    )
    if status_filter and status_filter != "all":
        stmt = stmt.where(Approval.status == status_filter)
    if entity_type and entity_type != "all":
        stmt = stmt.where(Approval.entity_type == entity_type)
    return list(db.execute(stmt).scalars().all())


def get_approval(db: Session, approval_id: str) -> Approval | None:
    return db.execute(
        select(Approval)
        .options(selectinload(Approval.communication))
        .where(Approval.id == approval_id)
    ).scalar_one_or_none()


def decide_approval(
    db: Session,
    *,
    approval_id: str,
    decision: Literal["approved", "rejected"],
    payload: ApprovalDecisionRequest,
) -> Approval | None:
    """
    Apply an intentional human approval or rejection decision.

    Guards against expired tokens, double-decisions, and missing records.
    """
    approval = get_approval(db, approval_id)
    if not approval:
        return None

    now = datetime.now(timezone.utc)
    if approval.status != "pending":
        raise ApprovalStateError(
            f"Approval is already '{approval.status}' and cannot be modified.",
            status_code=409,
        )

    if _as_utc(approval.expires_at) <= now:
        approval.status = "expired"
        approval.decided_at = now
        db.commit()
        raise ApprovalStateError(
            "Approval request has expired. Please generate a fresh draft.",
            status_code=410,
        )

    approval.status = decision
    approval.reviewed_by = payload.reviewed_by
    approval.decision_note = payload.decision_note
    approval.decided_at = now

    comm = approval.communication
    if comm is not None:
        if decision == "approved":
            if payload.edited_subject:
                comm.subject = payload.edited_subject
            if payload.edited_body_text:
                comm.body_text = payload.edited_body_text
            comm.status = "approved"
        else:
            comm.status = "rejected"

        db.add(
            LeadActivity(
                lead_id=comm.lead_id,
                event_type=f"communication_{decision}",
                description=(
                    f"Draft '{comm.subject}' was {decision} by {payload.reviewed_by}."
                    + (f" Note: {payload.decision_note}" if payload.decision_note else "")
                ),
                metadata_json={
                    "approval_id": approval.id,
                    "communication_id": comm.id,
                    "reviewed_by": payload.reviewed_by,
                },
            )
        )

    db.commit()
    db.refresh(approval)
    return get_approval(db, approval.id)
