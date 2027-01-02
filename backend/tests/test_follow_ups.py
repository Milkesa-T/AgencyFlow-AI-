import os
from datetime import datetime, timedelta, timezone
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
from app.models.follow_up import FollowUpTask  # noqa: E402
from app.models.lead import Lead  # noqa: E402
from app.services.email_drafter import EmailDraftingError  # noqa: E402

get_settings.cache_clear()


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


def _create_lead(db, status: str = "qualified") -> Lead:
    lead = Lead(
        dedupe_hash=f"hash-fu-{status}-{datetime.now(timezone.utc).timestamp()}",
        name="Liam O'Connor",
        email="liam@example.com",
        service_interest="web_development",
        budget_range="15k_50k",
        urgency="high",
        status=status,
        project_description="Looking to rebuild our client portal and integrate CRM.",
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


def test_schedule_follow_up_valid_and_past_rejected(client_and_db):
    client, SessionLocal = client_and_db
    with SessionLocal() as db:
        lead_id = _create_lead(db).id

    future_dt = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    created = client.post(
        f"/api/v1/leads/{lead_id}/follow-ups",
        json={
            "scheduled_for": future_dt,
            "sequence_number": 1,
            "note": "Check in if no reply after initial email",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "scheduled"
    assert body["sequence_number"] == 1

    # Past date rejected with 422
    past_dt = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    bad = client.post(
        f"/api/v1/leads/{lead_id}/follow-ups",
        json={"scheduled_for": past_dt},
    )
    assert bad.status_code == 422

    listed = client.get(f"/api/v1/leads/{lead_id}/follow-ups")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


def test_disqualified_lead_cannot_schedule_follow_up(client_and_db):
    client, SessionLocal = client_and_db
    with SessionLocal() as db:
        lead_id = _create_lead(db, status="disqualified").id

    future_dt = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    res = client.post(
        f"/api/v1/leads/{lead_id}/follow-ups",
        json={"scheduled_for": future_dt},
    )
    assert res.status_code == 409


def test_due_polling_and_trigger_creates_approval_gated_draft(client_and_db):
    client, SessionLocal = client_and_db
    with SessionLocal() as db:
        lead_id = _create_lead(db).id
        due_task = FollowUpTask(
            lead_id=lead_id,
            sequence_number=1,
            status="scheduled",
            scheduled_for=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        future_task = FollowUpTask(
            lead_id=lead_id,
            sequence_number=2,
            status="scheduled",
            scheduled_for=datetime.now(timezone.utc) + timedelta(days=3),
        )
        db.add_all([due_task, future_task])
        db.commit()
        due_id = due_task.id

    # Internal due endpoint requires X-Webhook-Secret
    assert client.get("/api/v1/internal/follow-ups/due").status_code == 401

    secret = get_settings().webhook_secret
    due_res = client.get(
        "/api/v1/internal/follow-ups/due",
        headers={"X-Webhook-Secret": secret},
    )
    assert due_res.status_code == 200
    assert due_res.json()["total"] == 1
    assert due_res.json()["items"][0]["id"] == due_id

    # Triggering due task falls back cleanly if Gemini is unavailable and creates pending_approval draft
    with patch(
        "app.services.communication_service.generate_personalized_email_draft",
        new=AsyncMock(side_effect=EmailDraftingError("No API key", 503)),
    ):
        trig = client.post(
            f"/api/v1/internal/follow-ups/{due_id}/trigger",
            headers={"X-Webhook-Secret": secret},
        )
    assert trig.status_code == 200
    trig_body = trig.json()
    assert trig_body["status"] == "completed"
    assert trig_body["communication_id"] is not None
    assert trig_body["executed_at"] is not None

    # Confirm draft landed in Approvals queue (never auto-sent)
    approvals = client.get("/api/v1/approvals?status=pending").json()
    assert approvals["total"] == 1
    assert approvals["items"][0]["communication_id"] == trig_body["communication_id"]


def test_reschedule_cancel_and_auto_cancel_on_disqualify(client_and_db):
    client, SessionLocal = client_and_db
    with SessionLocal() as db:
        lead_id = _create_lead(db).id

    t1 = client.post(
        f"/api/v1/leads/{lead_id}/follow-ups",
        json={
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "sequence_number": 1,
        },
    ).json()
    t2 = client.post(
        f"/api/v1/leads/{lead_id}/follow-ups",
        json={
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
            "sequence_number": 2,
        },
    ).json()

    # Reschedule t1 to a new future date
    new_dt = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    resched = client.patch(
        f"/api/v1/follow-ups/{t1['id']}/reschedule",
        json={"scheduled_for": new_dt, "note": "Moved to next week"},
    )
    assert resched.status_code == 200
    assert resched.json()["note"] == "Moved to next week"

    # Past reschedule rejected with 422
    bad_resched = client.patch(
        f"/api/v1/follow-ups/{t1['id']}/reschedule",
        json={"scheduled_for": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()},
    )
    assert bad_resched.status_code == 422

    # Cancel t1 explicitly
    cancelled = client.post(
        f"/api/v1/follow-ups/{t1['id']}/cancel",
        json={"reason": "Prospect asked to wait"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancelled_reason"] == "Prospect asked to wait"

    # Double-cancel blocked with 409
    assert client.post(f"/api/v1/follow-ups/{t1['id']}/cancel", json={}).status_code == 409

    # Disqualifying the lead auto-cancels remaining scheduled follow-up t2
    disq = client.patch(
        f"/api/v1/leads/{lead_id}/status",
        json={"status": "disqualified"},
    )
    assert disq.status_code == 200

    all_fu = client.get(f"/api/v1/leads/{lead_id}/follow-ups").json()["items"]
    t2_after = next(item for item in all_fu if item["id"] == t2["id"])
    assert t2_after["status"] == "cancelled"
    assert "disqualified" in (t2_after["cancelled_reason"] or "").lower()
