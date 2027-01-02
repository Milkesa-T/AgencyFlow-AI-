import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.communication import CommunicationLog
    from app.models.follow_up import FollowUpTask


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Lead(Base):
    """Inbound prospective customer enquiry and its deterministic qualification state."""

    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint("score >= 0 AND score <= 100", name="ck_leads_score_range"),
        Index("ix_leads_email_created", "email", "created_at"),
        Index("ix_leads_status_category", "status", "category"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    idempotency_key: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True, index=True
    )
    dedupe_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # Submitted contact & enquiry details
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    service_interest: Mapped[str] = mapped_column(String(100), nullable=False)
    budget_range: Mapped[str] = mapped_column(String(60), nullable=False)
    urgency: Mapped[str] = mapped_column(String(40), nullable=False, default="medium")
    project_description: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(60), nullable=False, default="website_form")

    # Deterministic qualification & workflow state
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="new")
    analysis_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="pending"
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="unqualified")
    assigned_to: Mapped[str | None] = mapped_column(String(120), nullable=True)
    acknowledgement_sent: Mapped[bool] = mapped_column(default=False, nullable=False)
    agent_notified: Mapped[bool] = mapped_column(default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    analysis: Mapped["LeadAnalysis | None"] = relationship(
        back_populates="lead", uselist=False, cascade="all, delete-orphan"
    )
    activities: Mapped[list["LeadActivity"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="desc(LeadActivity.created_at)",
    )
    communications: Mapped[list["CommunicationLog"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="desc(CommunicationLog.created_at)",
    )
    follow_ups: Mapped[list["FollowUpTask"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="asc(FollowUpTask.scheduled_for)",
    )


class LeadAnalysis(Base):
    """Validated structured extraction produced by Gemini for a lead."""

    __tablename__ = "lead_analyses"
    __table_args__ = (
        CheckConstraint(
            "ai_confidence >= 0.0 AND ai_confidence <= 1.0",
            name="ck_lead_analyses_confidence_range",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    requested_service: Mapped[str] = mapped_column(String(120), nullable=False)
    budget_tier: Mapped[str] = mapped_column(String(40), nullable=False)
    estimated_budget: Mapped[int | None] = mapped_column(Integer, nullable=True)
    urgency_level: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    key_requirements: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    missing_info: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    ai_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    raw_model: Mapped[str | None] = mapped_column(String(80), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    lead: Mapped["Lead"] = relationship(back_populates="analysis")


class LeadActivity(Base):
    """Audit trail of events for a lead (submission, webhook, AI analysis, status change)."""

    __tablename__ = "lead_activities"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    lead: Mapped["Lead"] = relationship(back_populates="activities")
