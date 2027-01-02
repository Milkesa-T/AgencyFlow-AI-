from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FollowUpChannel = Literal["email"]
FollowUpStatus = Literal[
    "scheduled",
    "processing",
    "completed",
    "cancelled",
    "skipped",
    "failed",
]


class FollowUpCreate(BaseModel):
    """Payload to schedule a follow-up for a lead."""

    scheduled_for: datetime
    sequence_number: int = Field(default=1, ge=1, le=20)
    channel: FollowUpChannel = "email"
    template_id: str | None = Field(default=None, min_length=36, max_length=36)
    note: str | None = Field(default=None, max_length=1000)


class FollowUpRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    lead_id: str
    communication_id: str | None
    template_id: str | None
    sequence_number: int
    channel: FollowUpChannel
    status: FollowUpStatus
    scheduled_for: datetime
    note: str | None
    cancelled_reason: str | None
    executed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class FollowUpListResponse(BaseModel):
    items: list[FollowUpRead]
    total: int


class FollowUpRescheduleRequest(BaseModel):
    """Payload to reschedule an existing follow-up task."""

    scheduled_for: datetime
    note: str | None = Field(default=None, max_length=1000)


class FollowUpCancelRequest(BaseModel):
    """Payload to cancel a scheduled follow-up task."""

    reason: str = Field(
        default="Cancelled by agency staff",
        min_length=2,
        max_length=255,
    )
