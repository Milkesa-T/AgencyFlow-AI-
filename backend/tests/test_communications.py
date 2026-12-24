import os
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.communication import CommunicationLog  # noqa: E402
from app.models.lead import Lead  # noqa: E402
from app.schemas.communication import (  # noqa: E402
    CommunicationRead,
    GeminiEmailDraftOutput,
)
from app.services.email_drafter import EmailDraftingError  # noqa: E402


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def _create_sample_lead(db) -> Lead:
    lead = Lead(
        dedupe_hash="hash-comm-test-1",
        name="Alex Rivera",
        email="alex@example.com",
        service_interest="ai_automation",
        budget_range="15k_50k",
        urgency="high",
        project_description="We want automated AI lead qualification and follow-up emails.",
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


def test_create_communication_log_and_serialize(db_session):
    lead = _create_sample_lead(db_session)

    comm = CommunicationLog(
        lead_id=lead.id,
        channel="email",
        direction="outbound",
        status="draft",
        recipient_email=lead.email,
        sender_email="hello@agencyflow.io",
        subject="Discovery call for your AI automation project",
        body_text="Hi Alex, thanks for reaching out about automating your lead pipeline...",
        ai_generated=True,
        ai_model="gemini-2.0-flash",
    )
    db_session.add(comm)
    db_session.commit()
    db_session.refresh(comm)

    serialized = CommunicationRead.model_validate(comm)
    assert serialized.lead_id == lead.id
    assert serialized.status == "draft"
    assert serialized.ai_generated is True
    assert len(lead.communications) == 1


def test_invalid_status_rejected_by_check_constraint(db_session):
    lead = _create_sample_lead(db_session)

    bad_comm = CommunicationLog(
        lead_id=lead.id,
        channel="email",
        direction="outbound",
        status="auto_sent_without_approval",
        recipient_email=lead.email,
        subject="Invalid status",
        body_text="This should fail the database check constraint.",
    )
    db_session.add(bad_comm)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_deleting_lead_cascades_to_communications(db_session):
    lead = _create_sample_lead(db_session)

    comm = CommunicationLog(
        lead_id=lead.id,
        recipient_email=lead.email,
        subject="Follow-up",
        body_text="Checking in on your project timeline.",
    )
    db_session.add(comm)
    db_session.commit()

    db_session.delete(lead)
    db_session.commit()

    remaining = db_session.query(CommunicationLog).all()
    assert remaining == []


@pytest.fixture()
def api_client():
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
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_draft_email_endpoint_persists_pending_approval(api_client):
    client, SessionLocal = api_client
    with SessionLocal() as db:
        lead = _create_sample_lead(db)
        lead_id = lead.id

    mock_draft = GeminiEmailDraftOutput(
        subject="Next steps for Acme AI lead automation",
        body_text="Hi Alex, thank you for sharing your goals around automated lead qualification. Let's schedule a 20-minute call.",
    )
    with patch(
        "app.services.communication_service.generate_personalized_email_draft",
        new=AsyncMock(return_value=(mock_draft, "gemini-2.0-flash")),
    ):
        res = client.post(
            f"/api/v1/leads/{lead_id}/draft-email",
            json={"tone": "professional"},
        )

    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "pending_approval"
    assert data["ai_generated"] is True
    assert data["ai_model"] == "gemini-2.0-flash"
    assert data["subject"] == "Next steps for Acme AI lead automation"

    list_res = client.get(f"/api/v1/leads/{lead_id}/communications")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1


def test_draft_email_handles_gemini_failure_and_missing_lead(api_client):
    client, SessionLocal = api_client
    with SessionLocal() as db:
        lead = _create_sample_lead(db)
        lead_id = lead.id

    with patch(
        "app.services.communication_service.generate_personalized_email_draft",
        new=AsyncMock(side_effect=EmailDraftingError("Gemini returned an invalid draft format.", 502)),
    ):
        bad_res = client.post(f"/api/v1/leads/{lead_id}/draft-email", json={})

    assert bad_res.status_code == 502

    # Ensure nothing was saved on failure
    list_res = client.get(f"/api/v1/leads/{lead_id}/communications")
    assert list_res.json()["total"] == 0

    # Missing lead returns 404
    not_found = client.post("/api/v1/leads/00000000-0000-0000-0000-000000000000/draft-email", json={})
    assert not_found.status_code == 404


def test_draft_email_requires_gemini_api_key(api_client, monkeypatch):
    client, SessionLocal = api_client
    with SessionLocal() as db:
        lead = _create_sample_lead(db)
        lead_id = lead.id

    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    res = client.post(f"/api/v1/leads/{lead_id}/draft-email", json={})
    assert res.status_code == 503
    get_settings.cache_clear()
