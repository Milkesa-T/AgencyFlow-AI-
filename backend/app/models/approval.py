import uuid
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.communication import CommunicationLog


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def default_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=72)


class Approval(Base):
    """
    Human-in-the-loop approval record for sensitive outbound actions
    (e.g., AI-drafted emails or proposals).
    """

    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('communication', 'proposal')",
            name="ck_approval_entity_type_valid",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired', 'cancelled')",
            name="ck_approval_status_valid",
        ),
        Index("ix_approvals_entity", "entity_type", "entity_id"),
        Index("ix_approvals_status_expires", "status", "expires_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    entity_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default="communication"
    )
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)

    communication_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("communication_logs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)

    requested_by: Mapped[str] = mapped_column(String(120), nullable=False, default="system")
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=default_expiry, nullable=False
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    communication: Mapped["CommunicationLog | None"] = relationship(
        back_populates="approvals"
    )
