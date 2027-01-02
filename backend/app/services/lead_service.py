import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.lead import Lead, LeadActivity, LeadAnalysis
from app.schemas.lead import LeadAnalysisCallback, LeadCreate
from app.services.n8n_client import trigger_n8n_lead_intake
from app.services.scoring import calculate_deterministic_score

DEDUPE_WINDOW_HOURS = 24


def compute_dedupe_hash(email: str, service_interest: str, project_description: str) -> str:
    normalized = f"{email.lower().strip()}|{service_interest}|{project_description.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _log_activity(
    db: Session,
    *,
    lead_id: str,
    event_type: str,
    description: str,
    metadata: dict | None = None,
) -> None:
    db.add(
        LeadActivity(
            lead_id=lead_id,
            event_type=event_type,
            description=description,
            metadata_json=metadata,
        )
    )


async def create_or_get_lead(db: Session, payload: LeadCreate) -> tuple[Lead, bool]:
    """
    Create a new lead or return an existing one if idempotency_key or recent
    content hash matches (duplicate detection).
    """
    if payload.idempotency_key:
        existing_by_key = db.execute(
            select(Lead)
            .options(selectinload(Lead.analysis))
            .where(Lead.idempotency_key == payload.idempotency_key)
        ).scalar_one_or_none()
        if existing_by_key:
            return existing_by_key, True

    dedupe_hash = compute_dedupe_hash(
        str(payload.email), payload.service_interest, payload.project_description
    )
    window_start = datetime.now(timezone.utc) - timedelta(hours=DEDUPE_WINDOW_HOURS)
    existing_recent = db.execute(
        select(Lead)
        .options(selectinload(Lead.analysis))
        .where(Lead.dedupe_hash == dedupe_hash, Lead.created_at >= window_start)
    ).scalar_one_or_none()
    if existing_recent:
        return existing_recent, True

    scoring = calculate_deterministic_score(
        budget_range=payload.budget_range,
        urgency=payload.urgency,
        service_interest=payload.service_interest,
        company=payload.company,
        phone=payload.phone,
        project_description=payload.project_description,
    )

    lead = Lead(
        idempotency_key=payload.idempotency_key,
        dedupe_hash=dedupe_hash,
        name=payload.name,
        email=str(payload.email).lower(),
        company=payload.company,
        phone=payload.phone,
        service_interest=payload.service_interest,
        budget_range=payload.budget_range,
        urgency=payload.urgency,
        project_description=payload.project_description,
        source=payload.source,
        status=scoring.recommended_status,
        analysis_status="pending",
        score=scoring.score,
        score_breakdown=scoring.breakdown,
        category=scoring.category,
        assigned_to=scoring.assigned_to,
    )
    db.add(lead)
    db.flush()

    _log_activity(
        db,
        lead_id=lead.id,
        event_type="lead_submitted",
        description=f"Enquiry submitted via {payload.source}. Initial deterministic score: {scoring.score}/100 ({scoring.category}).",
        metadata={"score_breakdown": scoring.breakdown},
    )
    db.commit()
    db.refresh(lead)

    # Trigger n8n asynchronously without failing the HTTP submission if n8n is down
    webhook_ok = await trigger_n8n_lead_intake(
        {
            "lead_id": lead.id,
            "name": lead.name,
            "email": lead.email,
            "company": lead.company,
            "service_interest": lead.service_interest,
            "budget_range": lead.budget_range,
            "urgency": lead.urgency,
            "project_description": lead.project_description,
            "initial_score": lead.score,
            "category": lead.category,
            "assigned_to": lead.assigned_to,
        }
    )

    lead.analysis_status = "processing" if webhook_ok else "pending_retry"
    _log_activity(
        db,
        lead_id=lead.id,
        event_type="n8n_webhook_dispatched" if webhook_ok else "n8n_webhook_failed",
        description=(
            "Lead intake workflow triggered in n8n."
            if webhook_ok
            else "n8n was unreachable; lead queued for retry."
        ),
    )
    db.commit()
    db.refresh(lead)
    return lead, False


def apply_ai_analysis(db: Session, lead_id: str, callback: LeadAnalysisCallback) -> Lead | None:
    """Persist validated Gemini extraction and recompute deterministic lead score."""
    lead = db.execute(
        select(Lead).options(selectinload(Lead.analysis)).where(Lead.id == lead_id)
    ).scalar_one_or_none()
    if not lead:
        return None

    ext = callback.extraction
    if lead.analysis:
        analysis = lead.analysis
        analysis.requested_service = ext.requested_service
        analysis.budget_tier = ext.budget_tier
        analysis.estimated_budget = ext.estimated_budget
        analysis.urgency_level = ext.urgency_level
        analysis.summary = ext.summary
        analysis.key_requirements = ext.key_requirements
        analysis.missing_info = ext.missing_info
        analysis.ai_confidence = ext.ai_confidence
        analysis.raw_model = callback.raw_model
    else:
        analysis = LeadAnalysis(
            lead_id=lead.id,
            requested_service=ext.requested_service,
            budget_tier=ext.budget_tier,
            estimated_budget=ext.estimated_budget,
            urgency_level=ext.urgency_level,
            summary=ext.summary,
            key_requirements=ext.key_requirements,
            missing_info=ext.missing_info,
            ai_confidence=ext.ai_confidence,
            raw_model=callback.raw_model,
        )
        db.add(analysis)

    scoring = calculate_deterministic_score(
        budget_range=lead.budget_range,
        urgency=lead.urgency,
        service_interest=lead.service_interest,
        company=lead.company,
        phone=lead.phone,
        project_description=lead.project_description,
        extraction=ext,
    )

    lead.score = scoring.score
    lead.score_breakdown = scoring.breakdown
    lead.category = scoring.category
    lead.assigned_to = scoring.assigned_to
    lead.analysis_status = "completed"
    lead.acknowledgement_sent = lead.acknowledgement_sent or callback.acknowledgement_sent
    lead.agent_notified = lead.agent_notified or callback.agent_notified

    _log_activity(
        db,
        lead_id=lead.id,
        event_type="ai_analysis_completed",
        description=f"Gemini extraction validated (confidence {ext.ai_confidence:.2f}). Score updated to {scoring.score}/100 ({scoring.category}).",
        metadata={
            "ai_confidence": ext.ai_confidence,
            "score": scoring.score,
            "acknowledgement_sent": lead.acknowledgement_sent,
            "agent_notified": lead.agent_notified,
        },
    )
    db.commit()
    db.refresh(lead)
    return lead


def list_leads(
    db: Session,
    *,
    category: str | None = None,
    status_filter: str | None = None,
    search: str | None = None,
) -> tuple[list[Lead], int, dict[str, int]]:
    stmt = select(Lead).options(selectinload(Lead.analysis)).order_by(Lead.created_at.desc())

    if category and category != "all":
        stmt = stmt.where(Lead.category == category)
    if status_filter and status_filter != "all":
        stmt = stmt.where(Lead.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Lead.name.ilike(pattern)
            | Lead.email.ilike(pattern)
            | Lead.company.ilike(pattern)
            | Lead.project_description.ilike(pattern)
        )

    items = list(db.execute(stmt).scalars().all())

    # Summary counts across all leads for dashboard KPI cards
    total_all = db.execute(select(func.count(Lead.id))).scalar_one()
    hot_count = db.execute(select(func.count(Lead.id)).where(Lead.category == "hot")).scalar_one()
    warm_count = db.execute(select(func.count(Lead.id)).where(Lead.category == "warm")).scalar_one()
    pending_ai = db.execute(
        select(func.count(Lead.id)).where(Lead.analysis_status != "completed")
    ).scalar_one()

    summary = {
        "total": total_all,
        "hot": hot_count,
        "warm": warm_count,
        "pending_analysis": pending_ai,
    }
    return items, len(items), summary


def get_lead_detail(db: Session, lead_id: str) -> Lead | None:
    return db.execute(
        select(Lead)
        .options(selectinload(Lead.analysis), selectinload(Lead.activities))
        .where(Lead.id == lead_id)
    ).scalar_one_or_none()


def update_lead_status(db: Session, lead_id: str, new_status: str) -> Lead | None:
    lead = db.execute(
        select(Lead).options(selectinload(Lead.analysis)).where(Lead.id == lead_id)
    ).scalar_one_or_none()
    if not lead:
        return None
    old_status = lead.status
    lead.status = new_status
    _log_activity(
        db,
        lead_id=lead.id,
        event_type="status_changed",
        description=f"Lead status changed from '{old_status}' to '{new_status}'.",
    )
    if new_status == "disqualified":
        from app.services.follow_up_service import cancel_scheduled_follow_ups_for_lead

        cancel_scheduled_follow_ups_for_lead(
            db,
            lead_id=lead.id,
            reason="Lead marked as disqualified",
        )
    db.commit()
    db.refresh(lead)
    return lead
