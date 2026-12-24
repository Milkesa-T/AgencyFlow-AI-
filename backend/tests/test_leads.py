import os
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["WEBHOOK_SECRET"] = "test_secret_123"

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


VALID_PAYLOAD = {
    "name": "Sarah Jenkins",
    "email": "sarah@acme.io",
    "company": "Acme Logistics",
    "phone": "+1-555-0199",
    "service_interest": "ai_automation",
    "budget_range": "15k_50k",
    "urgency": "high",
    "project_description": (
        "We need an automated inbound lead qualification pipeline connecting our "
        "website forms to our CRM, plus AI requirement summarization and Slack alerts."
    ),
    "source": "website_form",
    "idempotency_key": "idem-key-0001",
}


def test_health_endpoint(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_valid_lead_submission_and_deterministic_scoring(client: TestClient):
    with patch(
        "app.services.lead_service.trigger_n8n_lead_intake",
        new=AsyncMock(return_value=True),
    ):
        res = client.post("/api/v1/leads", json=VALID_PAYLOAD)

    assert res.status_code == 201
    body = res.json()
    assert body["duplicate"] is False
    lead = body["lead"]
    assert lead["email"] == "sarah@acme.io"
    assert lead["analysis_status"] == "processing"
    # 34 (15k_50k) + 20 (high) + 20 (ai_automation) + 15 (company+phone+len>=120) = 89
    assert lead["score"] == 89
    assert lead["category"] == "hot"
    assert "AI Solutions Team" in lead["assigned_to"]


def test_invalid_email_and_short_description_rejected(client: TestClient):
    bad_payload = {
        **VALID_PAYLOAD,
        "email": "not-an-email",
        "project_description": "too short",
    }
    res = client.post("/api/v1/leads", json=bad_payload)
    assert res.status_code == 422


def test_duplicate_idempotency_key_returns_existing_lead(client: TestClient):
    with patch(
        "app.services.lead_service.trigger_n8n_lead_intake",
        new=AsyncMock(return_value=True),
    ) as mock_n8n:
        first = client.post("/api/v1/leads", json=VALID_PAYLOAD)
        second = client.post("/api/v1/leads", json=VALID_PAYLOAD)

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["duplicate"] is True
    assert first.json()["lead"]["id"] == second.json()["lead"]["id"]
    assert mock_n8n.await_count == 1


def test_n8n_unavailable_degrades_gracefully(client: TestClient):
    with patch(
        "app.services.lead_service.trigger_n8n_lead_intake",
        new=AsyncMock(return_value=False),
    ):
        res = client.post("/api/v1/leads", json=VALID_PAYLOAD)

    assert res.status_code == 201
    lead = res.json()["lead"]
    assert lead["analysis_status"] == "pending_retry"
    assert lead["score"] == 89


def test_ai_analysis_callback_validation_and_persistence(client: TestClient):
    with patch(
        "app.services.lead_service.trigger_n8n_lead_intake",
        new=AsyncMock(return_value=True),
    ):
        created = client.post("/api/v1/leads", json=VALID_PAYLOAD).json()["lead"]

    lead_id = created["id"]

    # Unauthorized without webhook secret
    unauth = client.post(
        f"/api/v1/internal/leads/{lead_id}/analysis",
        json={"extraction": {}},
    )
    assert unauth.status_code == 401

    # Invalid AI output (confidence > 1.0) rejected by Pydantic
    invalid_ai = client.post(
        f"/api/v1/internal/leads/{lead_id}/analysis",
        headers={"X-Webhook-Secret": "test_secret_123"},
        json={
            "extraction": {
                "requested_service": "AI Automation",
                "budget_tier": "high",
                "estimated_budget": 25000,
                "urgency_level": "high",
                "summary": "Client wants end-to-end CRM lead automation.",
                "key_requirements": ["Form intake", "CRM sync", "AI summary"],
                "missing_info": [],
                "ai_confidence": 1.8,
            }
        },
    )
    assert invalid_ai.status_code == 422

    # Valid AI output persists and marks acknowledgement/notification
    valid_ai = client.post(
        f"/api/v1/internal/leads/{lead_id}/analysis",
        headers={"X-Webhook-Secret": "test_secret_123"},
        json={
            "extraction": {
                "requested_service": "AI Automation",
                "budget_tier": "high",
                "estimated_budget": 25000,
                "urgency_level": "high",
                "summary": "Client wants end-to-end CRM lead automation with AI summaries.",
                "key_requirements": ["Form intake", "CRM sync", "AI summary"],
                "missing_info": ["Preferred CRM vendor"],
                "ai_confidence": 0.91,
            },
            "acknowledgement_sent": True,
            "agent_notified": True,
        },
    )
    assert valid_ai.status_code == 200
    updated = valid_ai.json()
    assert updated["analysis_status"] == "completed"
    assert updated["acknowledgement_sent"] is True
    assert updated["agent_notified"] is True
    assert updated["analysis"]["ai_confidence"] == pytest.approx(0.91)


def test_dashboard_list_filter_and_detail_endpoints(client: TestClient):
    with patch(
        "app.services.lead_service.trigger_n8n_lead_intake",
        new=AsyncMock(return_value=True),
    ):
        created = client.post("/api/v1/leads", json=VALID_PAYLOAD).json()["lead"]

    listing = client.get("/api/v1/leads?category=hot&search=Acme")
    assert listing.status_code == 200
    data = listing.json()
    assert data["total"] == 1
    assert data["summary"]["hot"] == 1

    detail = client.get(f"/api/v1/leads/{created['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["activities"]) >= 2

    patched = client.patch(
        f"/api/v1/leads/{created['id']}/status",
        json={"status": "contacted"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "contacted"
