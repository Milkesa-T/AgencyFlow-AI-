from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CommunicationChannel = Literal["email"]
CommunicationDirection = Literal["outbound", "inbound"]
CommunicationStatus = Literal[
    "draft",
    "pending_approval",
    "approved",
    "rejected",
    "sending",
    "sent",
    "failed",
]


class CommunicationDraftCreate(BaseModel):
    """Schema for creating or storing an email communication draft."""

    lead_id: str = Field(..., min_length=36, max_length=36)
    recipient_email: EmailStr
    sender_email: str | None = None
    subject: str = Field(..., min_length=3, max_length=255)
    body_text: str = Field(..., min_length=10, max_length=20000)
    body_html: str | None = Field(default=None, max_length=40000)
    channel: CommunicationChannel = "email"
    direction: CommunicationDirection = "outbound"
    ai_generated: bool = False
    ai_model: str | None = Field(default=None, max_length=80)


class CommunicationRead(BaseModel):
    """Serialized communication log record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    lead_id: str
    channel: CommunicationChannel
    direction: CommunicationDirection
    status: CommunicationStatus
    recipient_email: EmailStr
    sender_email: str | None
    subject: str
    body_text: str
    body_html: str | None
    ai_generated: bool
    ai_model: str | None
    provider_message_id: str | None
    error_message: str | None
    sent_at: datetime | None
    created_at: datetime
    updated_at: datetime


class GeminiEmailDraftOutput(BaseModel):
    """Strict schema for validating Gemini's personalized email draft."""

    subject: str = Field(..., min_length=5, max_length=255)
    body_text: str = Field(..., min_length=20, max_length=10000)


class DraftEmailRequest(BaseModel):
    """Optional parameters when requesting an AI-generated email draft."""

    tone: Literal["professional", "friendly", "concise"] = "professional"
    goal: str = Field(
        default="Schedule a 20-minute discovery call to clarify requirements and timeline.",
        min_length=5,
        max_length=300,
    )


class CommunicationListResponse(BaseModel):
    items: list[CommunicationRead]
    total: int
    summary: dict[str, int] | None = None


class CommunicationAuditApproval(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: str
    requested_by: str
    reviewed_by: str | None
    decision_note: str | None
    decided_at: datetime | None
    created_at: datetime


class CommunicationAuditEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_type: str
    description: str
    metadata_json: dict | None
    created_at: datetime


class CommunicationAuditResponse(BaseModel):
    communication: CommunicationRead
    approvals: list[CommunicationAuditApproval]
    events: list[CommunicationAuditEvent]


class DeliveryStatusCallback(BaseModel):
    """Callback payload from n8n reporting email delivery outcome."""

    status: Literal["sent", "failed"]
    provider_message_id: str | None = Field(default=None, max_length=255)
    error_message: str | None = Field(default=None, max_length=2000)
