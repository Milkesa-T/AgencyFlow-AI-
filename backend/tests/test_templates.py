import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.lead import Lead  # noqa: E402


@pytest.fixture()
def client_and_db():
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


def test_template_crud_and_duplicate_slug_conflict(client_and_db):
    client, _ = client_and_db

    payload = {
        "slug": "discovery-call-invite",
        "name": "Discovery Call Invite",
        "category": "meeting_invite",
        "subject_template": "Let's discuss {{company}}'s {{service_interest}} project",
        "body_template": "Hi {{name}}, thanks for reaching out to {{assigned_to}} about {{service_interest}}.",
    }
    created = client.post("/api/v1/templates", json=payload)
    assert created.status_code == 201
    template_id = created.json()["id"]

    # Duplicate slug rejected with 409
    dup = client.post("/api/v1/templates", json=payload)
    assert dup.status_code == 409

    # List & filter
    listed = client.get("/api/v1/templates?category=meeting_invite&active_only=true")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    # Update
    updated = client.patch(
        f"/api/v1/templates/{template_id}",
        json={"name": "Updated Discovery Invite", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Discovery Invite"
    assert updated.json()["is_active"] is False

    # Active-only filter excludes inactive template
    active_list = client.get("/api/v1/templates?active_only=true")
    assert active_list.json()["total"] == 0

    # Delete
    deleted = client.delete(f"/api/v1/templates/{template_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/templates/{template_id}").status_code == 404


def test_render_template_for_lead_creates_pending_approval_draft(client_and_db):
    client, SessionLocal = client_and_db
    with SessionLocal() as db:
        lead = Lead(
            dedupe_hash="hash-tpl-test-1",
            name="Jordan Lee",
            email="jordan@northstar.io",
            company="Northstar Labs",
            service_interest="web_development",
            budget_range="15k_50k",
            urgency="high",
            project_description="We need a redesigned SaaS marketing site with Next.js.",
            assigned_to="Full-Stack Engineering Team",
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)
        lead_id = lead.id

    tpl = client.post(
        "/api/v1/templates",
        json={
            "slug": "initial-welcome",
            "name": "Initial Welcome",
            "category": "initial_response",
            "subject_template": "Next steps for {{company}} ({{service_interest}})",
            "body_template": "Hi {{name}}, {{assigned_to}} reviewed your {{budget_range}} project. {{custom_note}}",
        },
    ).json()

    rendered = client.post(
        f"/api/v1/templates/{tpl['id']}/render-for-lead/{lead_id}",
        json={
            "save_as_draft": True,
            "extra_variables": {"custom_note": "Are you free Thursday?"},
        },
    )
    assert rendered.status_code == 200
    body = rendered.json()
    assert body["subject"] == "Next steps for Northstar Labs (web development)"
    assert "Full-Stack Engineering Team" in body["body_text"]
    assert "Are you free Thursday?" in body["body_text"]
    assert body["communication_id"] is not None

    # Confirm draft exists in lead's communications as pending_approval
    comms = client.get(f"/api/v1/leads/{lead_id}/communications").json()
    assert comms["total"] == 1
    assert comms["items"][0]["status"] == "pending_approval"
    assert comms["items"][0]["ai_generated"] is False


def test_render_inactive_template_returns_400(client_and_db):
    client, SessionLocal = client_and_db
    with SessionLocal() as db:
        lead = Lead(
            dedupe_hash="hash-tpl-test-2",
            name="Maya Patel",
            email="maya@example.com",
            service_interest="consulting",
            budget_range="5k_15k",
            urgency="medium",
            project_description="Looking for architecture review of our backend API.",
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)
        lead_id = lead.id

    tpl = client.post(
        "/api/v1/templates",
        json={
            "slug": "archived-tpl",
            "name": "Archived",
            "category": "general",
            "subject_template": "Hello {{name}}",
            "body_template": "This template is disabled.",
            "is_active": False,
        },
    ).json()

    res = client.post(
        f"/api/v1/templates/{tpl['id']}/render-for-lead/{lead_id}",
        json={"save_as_draft": False},
    )
    assert res.status_code == 400
