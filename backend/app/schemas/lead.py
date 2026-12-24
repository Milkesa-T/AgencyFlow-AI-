from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

ServiceInterest = Literal[
    "web_development",
    "ai_automation",
    "crm_integration",
    "ui_ux_design",
    "growth_marketing",
    "consulting",
    "other",
]

BudgetRange = Literal[
    "under_2k",
    "2k_5k",
    "5k_15k",
    "15k_50k",
    "50k_plus",
    "unsure",
]

UrgencyLevel = Literal["low", "medium", "high", "urgent"]

LeadStatus = Literal["new", "qualified", "contacted", "nurture", "disqualified"]


class LeadCreate(BaseModel):
    """Validated customer enquiry payload."""

    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    company: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=40)
    service_interest: ServiceInterest
    budget_range: BudgetRange
    urgency: UrgencyLevel = "medium"
    project_description: str = Field(..., min_length=20, max_length=5000)
    source: str = Field(default="website_form", min_length=2, max_length=60)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator("name", "company", "phone", "project_description", mode="before")
    @classmethod
    def strip_whitespace(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class GeminiExtractionOutput(BaseModel):
    """Strict schema for validating Gemini's structured extraction response."""

    requested_service: str = Field(..., min_length=2, max_length=120)
    budget_tier: Literal["low", "medium", "high", "enterprise", "unknown"]
    estimated_budget: int | None = Field(default=None, ge=0, le=10_000_000)
    urgency_level: UrgencyLevel
    summary: str = Field(..., min_length=10, max_length=1500)
    key_requirements: list[str] = Field(default_factory=list, max_length=15)
    missing_info: list[str] = Field(default_factory=list, max_length=10)
    ai_confidence: float = Field(..., ge=0.0, le=1.0)


class LeadAnalysisCallback(BaseModel):
    """Payload posted by n8n after Gemini extraction + notifications."""

    extraction: GeminiExtractionOutput
    raw_model: str | None = Field(default="gemini-2.0-flash", max_length=80)
    acknowledgement_sent: bool = False
    agent_notified: bool = False


class LeadStatusUpdate(BaseModel):
    """Payload to manually update a lead's workflow status."""

    status: LeadStatus


class LeadAnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    requested_service: str
    budget_tier: str
    estimated_budget: int | None
    urgency_level: str
    summary: str
    key_requirements: list[str]
    missing_info: list[str]
    ai_confidence: float
    raw_model: str | None
    created_at: datetime


class LeadActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_type: str
    description: str
    metadata_json: dict | None
    created_at: datetime


class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: EmailStr
    company: str | None
    phone: str | None
    service_interest: str
    budget_range: str
    urgency: str
    project_description: str
    source: str
    status: str
    analysis_status: str
    score: int
    score_breakdown: dict | None
    category: str
    assigned_to: str | None
    acknowledgement_sent: bool
    agent_notified: bool
    created_at: datetime
    updated_at: datetime
    analysis: LeadAnalysisRead | None = None


class LeadDetailRead(LeadRead):
    activities: list[LeadActivityRead] = []


class LeadCreateResponse(BaseModel):
    lead: LeadRead
    duplicate: bool = False
    message: str


class LeadListResponse(BaseModel):
    items: list[LeadRead]
    total: int
    summary: dict[str, int]
