from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.template import (
    EmailTemplateCreate,
    EmailTemplateListResponse,
    EmailTemplateRead,
    EmailTemplateUpdate,
    RenderTemplateForLeadRequest,
    RenderedTemplateResponse,
)
from app.services import template_service
from app.services.template_service import TemplateConflictError

router = APIRouter(prefix="/api/v1/templates", tags=["templates"])


@router.get("", response_model=EmailTemplateListResponse)
def list_templates(
    category: str | None = Query(default=None),
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> EmailTemplateListResponse:
    items = template_service.list_templates(
        db, category=category, active_only=active_only
    )
    return EmailTemplateListResponse(
        items=[EmailTemplateRead.model_validate(item) for item in items],
        total=len(items),
    )


@router.post("", response_model=EmailTemplateRead, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: EmailTemplateCreate,
    db: Session = Depends(get_db),
) -> EmailTemplateRead:
    try:
        template = template_service.create_template(db, payload)
    except TemplateConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    return EmailTemplateRead.model_validate(template)


@router.get("/{template_id}", response_model=EmailTemplateRead)
def get_template(template_id: str, db: Session = Depends(get_db)) -> EmailTemplateRead:
    template = template_service.get_template(db, template_id)
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Template not found."
        )
    return EmailTemplateRead.model_validate(template)


@router.patch("/{template_id}", response_model=EmailTemplateRead)
def update_template(
    template_id: str,
    payload: EmailTemplateUpdate,
    db: Session = Depends(get_db),
) -> EmailTemplateRead:
    template = template_service.update_template(db, template_id, payload)
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Template not found."
        )
    return EmailTemplateRead.model_validate(template)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(template_id: str, db: Session = Depends(get_db)) -> None:
    deleted = template_service.delete_template(db, template_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Template not found."
        )


@router.post(
    "/{template_id}/render-for-lead/{lead_id}",
    response_model=RenderedTemplateResponse,
)
def render_template_for_lead(
    template_id: str,
    lead_id: str,
    payload: RenderTemplateForLeadRequest = RenderTemplateForLeadRequest(),
    db: Session = Depends(get_db),
) -> RenderedTemplateResponse:
    rendered, error = template_service.render_template_for_lead(
        db, template_id=template_id, lead_id=lead_id, request=payload
    )
    if error:
        code = (
            status.HTTP_400_BAD_REQUEST
            if "inactive" in error.lower()
            else status.HTTP_404_NOT_FOUND
        )
        raise HTTPException(status_code=code, detail=error)
    assert rendered is not None
    return rendered
