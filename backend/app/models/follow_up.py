import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.lead import Lead


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FollowUpTask(Base):
    """Scheduled follow-up task for a lead, executed via n8n and gated by human approval."""

    __tablename__ = "follow_up_tasks"
    __table_args__ = (
        CheckConstraint("channel IN ('email')", name="ck_followup_channel_valid"),
        CheckConstraint(
            "status IN ('scheduled', 'processing', 'completed', 'cancelled', 'skipped', 'failed')",
            name="ck_followup_status_valid",
        ),
        CheckConstraint("sequence_number >= 1", name="ck_followup_sequence_positive"),
        Index("ix_followup_lead_status", "lead_id", "status"),
        Index("ix_followup_status_scheduled", "status", "scheduled_for"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    communication_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("communication_logs.id", ondelete="SET NULL"),
        nullable=True,
    )
    template_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("email_templates.id", ondelete="SET NULL"),
        nullable=True,
    )

    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="email")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="scheduled")

    scheduled_for: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    lead: Mapped["Lead"] = relationship(back_populates="follow_ups")
