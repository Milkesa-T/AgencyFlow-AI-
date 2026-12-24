from dataclasses import dataclass

from app.schemas.lead import GeminiExtractionOutput

BUDGET_POINTS: dict[str, int] = {
    "50k_plus": 40,
    "15k_50k": 34,
    "5k_15k": 24,
    "2k_5k": 14,
    "under_2k": 5,
    "unsure": 10,
}

URGENCY_POINTS: dict[str, int] = {
    "urgent": 25,
    "high": 20,
    "medium": 12,
    "low": 5,
}

SERVICE_FIT_POINTS: dict[str, int] = {
    "ai_automation": 20,
    "web_development": 18,
    "crm_integration": 18,
    "ui_ux_design": 14,
    "growth_marketing": 12,
    "consulting": 14,
    "other": 8,
}

ASSIGNMENT_BY_SERVICE: dict[str, str] = {
    "ai_automation": "AI Solutions Team",
    "crm_integration": "Automation & CRM Team",
    "web_development": "Full-Stack Engineering Team",
    "ui_ux_design": "Product Design Team",
    "growth_marketing": "Growth Strategy Team",
    "consulting": "Senior Solutions Architect",
    "other": "General Intake Queue",
}


@dataclass(frozen=True)
class ScoringResult:
    score: int
    breakdown: dict[str, int]
    category: str
    assigned_to: str
    recommended_status: str


def calculate_deterministic_score(
    *,
    budget_range: str,
    urgency: str,
    service_interest: str,
    company: str | None,
    phone: str | None,
    project_description: str,
    extraction: GeminiExtractionOutput | None = None,
) -> ScoringResult:
    """
    Calculate a deterministic 0-100 lead score using documented business rules.

    Note: AI confidence is intentionally excluded from the score calculation.
    """
    budget_pts = BUDGET_POINTS.get(budget_range, 10)
    urgency_pts = URGENCY_POINTS.get(urgency, 10)
    service_pts = SERVICE_FIT_POINTS.get(service_interest, 8)

    # Completeness & context points (max 15)
    completeness_pts = 0
    if company:
        completeness_pts += 5
    if phone:
        completeness_pts += 4
    if len(project_description) >= 120:
        completeness_pts += 6
    elif len(project_description) >= 50:
        completeness_pts += 3

    # Optional deterministic boost when extracted requirements are rich
    if extraction and len(extraction.key_requirements) >= 3:
        completeness_pts = min(15, completeness_pts + 2)

    total = max(0, min(100, budget_pts + urgency_pts + service_pts + completeness_pts))

    if total >= 75:
        category = "hot"
        recommended_status = "qualified"
    elif total >= 50:
        category = "warm"
        recommended_status = "qualified"
    elif total >= 30:
        category = "cold"
        recommended_status = "nurture"
    else:
        category = "unqualified"
        recommended_status = "new"

    assigned_to = ASSIGNMENT_BY_SERVICE.get(service_interest, "General Intake Queue")
    if category == "hot":
        assigned_to = f"Senior Lead — {assigned_to}"

    return ScoringResult(
        score=total,
        breakdown={
            "budget": budget_pts,
            "urgency": urgency_pts,
            "service_fit": service_pts,
            "completeness": completeness_pts,
        },
        category=category,
        assigned_to=assigned_to,
        recommended_status=recommended_status,
    )
