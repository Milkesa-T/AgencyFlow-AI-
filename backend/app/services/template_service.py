import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.communication import CommunicationLog
from app.models.lead import Lead, LeadActivity
from app.models.template import EmailTemplate
from app.schemas.template import (
    EmailTemplateCreate,
    EmailTemplateUpdate,
    RenderTemplateForLeadRequest,
    RenderedTemplateResponse,
)
from app.services.approval_service import create_approval_for_communication

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


class TemplateConflictError(Exception):
    """Raised when a template slug already exists."""


def _render_text(template_str: str, context: dict[str, str]) -> str:
    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        return context.get(key, match.group(0))

    return PLACEHOLDER_PATTERN.sub(_replace, template_str)


def build_lead_template_context(
    lead: Lead, extra_variables: dict[str, str] | None = None
) -> dict[str, str]:
    """Build safe string substitution variables from a Lead and optional analysis."""
    context = {
        "name": lead.name,
        "email": lead.email,
        "company": lead.company or "your team",
        "service_interest": lead.service_interest.replace("_", " "),
        "budget_range": lead.budget_range.replace("_", " "),
        "urgency": lead.urgency,
        "assigned_to": lead.assigned_to or "our solutions team",
        "summary": lead.analysis.summary if lead.analysis else lead.project_description[:200],
    }
    if extra_variables:
        for k, v in extra_variables.items():
            if k.isidentifier() and isinstance(v, str):
                context[k] = v
    return context


def list_templates(
    db: Session,
    *,
    category: str | None = None,
    active_only: bool = False,
) -> list[EmailTemplate]:
    stmt = select(EmailTemplate).order_by(EmailTemplate.created_at.desc())
    if category and category != "all":
        stmt = stmt.where(EmailTemplate.category == category)
    if active_only:
        stmt = stmt.where(EmailTemplate.is_active.is_(True))
    return list(db.execute(stmt).scalars().all())


def get_template(db: Session, template_id: str) -> EmailTemplate | None:
    return db.execute(
        select(EmailTemplate).where(EmailTemplate.id == template_id)
    ).scalar_one_or_none()


def create_template(db: Session, payload: EmailTemplateCreate) -> EmailTemplate:
    template = EmailTemplate(
        slug=payload.slug,
        name=payload.name,
        category=payload.category,
        subject_template=payload.subject_template,
        body_template=payload.body_template,
        is_active=payload.is_active,
    )
    db.add(template)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise TemplateConflictError(
            f"A template with slug '{payload.slug}' already exists."
        ) from exc
    db.refresh(template)
    return template


def update_template(
    db: Session, template_id: str, payload: EmailTemplateUpdate
) -> EmailTemplate | None:
    template = get_template(db, template_id)
    if not template:
        return None

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(template, field, value)

    db.commit()
    db.refresh(template)
    return template


def delete_template(db: Session, template_id: str) -> bool:
    template = get_template(db, template_id)
    if not template:
        return False
    db.delete(template)
    db.commit()
    return True


def render_template_for_lead(
    db: Session,
    *,
    template_id: str,
    lead_id: str,
    request: RenderTemplateForLeadRequest,
) -> tuple[RenderedTemplateResponse | None, str | None]:
    """
    Render an active template for a lead.

    Returns (response, error_reason). If either template or lead is missing,
    returns (None, reason).
    """
    template = get_template(db, template_id)
    if not template:
        return None, "Template not found."
    if not template.is_active:
        return None, "Template is inactive."

    lead = db.execute(
        select(Lead).options(selectinload(Lead.analysis)).where(Lead.id == lead_id)
    ).scalar_one_or_none()
    if not lead:
        return None, "Lead not found."

    context = build_lead_template_context(lead, request.extra_variables)
    rendered_subject = _render_text(template.subject_template, context)
    rendered_body = _render_text(template.body_template, context)

    communication_id: str | None = None
    if request.save_as_draft:
        settings = get_settings()
        comm = CommunicationLog(
            lead_id=lead.id,
            channel="email",
            direction="outbound",
            status="pending_approval",
            recipient_email=lead.email,
            sender_email=settings.smtp_from,
            subject=rendered_subject,
            body_text=rendered_body,
            ai_generated=False,
        )
        db.add(comm)
        db.flush()
        communication_id = comm.id
        create_approval_for_communication(db, comm, requested_by="template_renderer")
        db.add(
            LeadActivity(
                lead_id=lead.id,
                event_type="template_email_drafted",
                description=f"Template '{template.name}' rendered into a draft awaiting approval.",
                metadata_json={"template_id": template.id, "communication_id": comm.id},
            )
        )
        db.commit()

    return (
        RenderedTemplateResponse(
            template_id=template.id,
            lead_id=lead.id,
            subject=rendered_subject,
            body_text=rendered_body,
            communication_id=communication_id,
        ),
        None,
    )
