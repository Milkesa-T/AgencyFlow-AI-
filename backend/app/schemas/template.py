from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TemplateCategory = Literal[
    "initial_response",
    "follow_up",
    "meeting_invite",
    "proposal",
    "general",
]


class EmailTemplateCreate(BaseModel):
    slug: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    name: str = Field(..., min_length=2, max_length=120)
    category: TemplateCategory = "general"
    subject_template: str = Field(..., min_length=3, max_length=255)
    body_template: str = Field(..., min_length=10, max_length=20000)
    is_active: bool = True

    @field_validator("slug", mode="before")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower() if isinstance(value, str) else value


class EmailTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    category: TemplateCategory | None = None
    subject_template: str | None = Field(default=None, min_length=3, max_length=255)
    body_template: str | None = Field(default=None, min_length=10, max_length=20000)
    is_active: bool | None = None


class EmailTemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    name: str
    category: TemplateCategory
    subject_template: str
    body_template: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class EmailTemplateListResponse(BaseModel):
    items: list[EmailTemplateRead]
    total: int


class RenderTemplateForLeadRequest(BaseModel):
    save_as_draft: bool = True
    extra_variables: dict[str, str] = Field(default_factory=dict)


class RenderedTemplateResponse(BaseModel):
    template_id: str
    lead_id: str
    subject: str
    body_text: str
    communication_id: str | None = None
