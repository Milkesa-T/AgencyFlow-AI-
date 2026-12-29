from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ApprovalEntityType = Literal["communication", "proposal"]
ApprovalStatus = Literal["pending", "approved", "rejected", "expired", "cancelled"]


class ApprovalCommunicationPreview(BaseModel):
    """Lightweight communication preview embedded in approval responses."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    lead_id: str
    recipient_email: str
    subject: str
    body_text: str
    status: str
    ai_generated: bool
    ai_model: str | None


class ApprovalRead(BaseModel):
    """Serialized approval record (intentionally excludes token_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    entity_type: ApprovalEntityType
    entity_id: str
    communication_id: str | None
    status: ApprovalStatus
    requested_by: str
    reviewed_by: str | None
    decision_note: str | None
    expires_at: datetime
    decided_at: datetime | None
    created_at: datetime
    updated_at: datetime
    communication: ApprovalCommunicationPreview | None = None


class ApprovalDecisionRequest(BaseModel):
    """Payload for approving or rejecting an approval request via POST."""

    reviewed_by: str = Field(default="agency_reviewer", min_length=2, max_length=120)
    decision_note: str | None = Field(default=None, max_length=1000)
    edited_subject: str | None = Field(default=None, min_length=3, max_length=255)
    edited_body_text: str | None = Field(default=None, min_length=10, max_length=20000)


class ApprovalListResponse(BaseModel):
    items: list[ApprovalRead]
    total: int
