import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.approval import Approval
    from app.models.lead import Lead


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CommunicationLog(Base):
    """Tracks every outbound/inbound communication draft, approval state, and delivery outcome."""

    __tablename__ = "communication_logs"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('email')",
            name="ck_comm_channel_valid",
        ),
        CheckConstraint(
            "direction IN ('outbound', 'inbound')",
            name="ck_comm_direction_valid",
        ),
        CheckConstraint(
            "status IN ('draft', 'pending_approval', 'approved', 'rejected', 'sending', 'sent', 'failed')",
            name="ck_comm_status_valid",
        ),
        Index("ix_comm_lead_created", "lead_id", "created_at"),
        Index("ix_comm_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )

    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="email")
    direction: Mapped[str] = mapped_column(String(20), nullable=False, default="outbound")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")

    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    sender_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    body_html: Mapped[str | None] = mapped_column(Text, nullable=True)

    ai_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ai_model: Mapped[str | None] = mapped_column(String(80), nullable=True)

    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    lead: Mapped["Lead"] = relationship(back_populates="communications")
    approvals: Mapped[list["Approval"]] = relationship(
        back_populates="communication",
        cascade="all, delete-orphan",
        order_by="desc(Approval.created_at)",
    )
