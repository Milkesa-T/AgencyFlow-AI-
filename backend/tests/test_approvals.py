import hashlib
import os
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.approval import Approval  # noqa: E402
from app.models.communication import CommunicationLog  # noqa: E402
from app.models.lead import Lead  # noqa: E402
from app.schemas.approval import ApprovalRead  # noqa: E402
from app.schemas.communication import GeminiEmailDraftOutput  # noqa: E402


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


def _create_lead_and_comm(db) -> tuple[Lead, CommunicationLog]:
    lead = Lead(
        dedupe_hash="hash-approval-test-1",
        name="Elena Rostova",
        email="elena@example.com",
        service_interest="ai_automation",
        budget_range="15k_50k",
        urgency="high",
        project_description="Looking for an end-to-end CRM and AI follow-up pipeline.",
    )
    db.add(lead)
    db.flush()

    comm = CommunicationLog(
        lead_id=lead.id,
        channel="email",
        direction="outbound",
        status="pending_approval",
        recipient_email=lead.email,
        sender_email="hello@agencyflow.io",
        subject="Discovery call for your automation project",
        body_text="Hi Elena, we reviewed your CRM requirements and would love to schedule a call.",
        ai_generated=True,
        ai_model="gemini-2.0-flash",
    )
    db.add(comm)
    db.commit()
    db.refresh(lead)
    db.refresh(comm)
    return lead, comm


def test_create_approval_and_exclude_token_hash_from_serialization(db_session):
    _, comm = _create_lead_and_comm(db_session)
    token_hash = hashlib.sha256(b"secret-raw-token-1").hexdigest()

    approval = Approval(
        entity_type="communication",
        entity_id=comm.id,
        communication_id=comm.id,
        status="pending",
        token_hash=token_hash,
        requested_by="ai_drafter",
    )
    db_session.add(approval)
    db_session.commit()
    db_session.refresh(approval)

    serialized = ApprovalRead.model_validate(approval).model_dump()
    assert serialized["entity_type"] == "communication"
    assert serialized["communication_id"] == comm.id
    assert serialized["status"] == "pending"
    assert "token_hash" not in serialized
    assert len(comm.approvals) == 1


def test_invalid_approval_status_and_entity_type_rejected(db_session):
    _, comm = _create_lead_and_comm(db_session)

    bad_status = Approval(
        entity_type="communication",
        entity_id=comm.id,
        communication_id=comm.id,
        status="auto_approved",
        token_hash=hashlib.sha256(b"tok-bad-status").hexdigest(),
    )
    db_session.add(bad_status)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    bad_entity = Approval(
        entity_type="unknown_entity",
        entity_id=comm.id,
        communication_id=comm.id,
        status="pending",
        token_hash=hashlib.sha256(b"tok-bad-entity").hexdigest(),
    )
    db_session.add(bad_entity)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_duplicate_token_hash_rejected_and_cascade_delete_works(db_session):
    _, comm = _create_lead_and_comm(db_session)
    shared_hash = hashlib.sha256(b"duplicate-token").hexdigest()

    first = Approval(
        entity_type="communication",
        entity_id=comm.id,
        communication_id=comm.id,
        token_hash=shared_hash,
    )
    db_session.add(first)
    db_session.commit()

    second = Approval(
        entity_type="communication",
        entity_id=comm.id,
        communication_id=comm.id,
        token_hash=shared_hash,
    )
    db_session.add(second)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    db_session.delete(comm)
    db_session.commit()
    assert db_session.query(Approval).all() == []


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


def test_ai_draft_creates_pending_approval_and_post_approve_with_edits(api_client):
    client, SessionLocal = api_client
    with SessionLocal() as db:
        lead = Lead(
            dedupe_hash="hash-approval-api-1",
            name="Sophia Chen",
            email="sophia@example.com",
            service_interest="ai_automation",
            budget_range="15k_50k",
            urgency="high",
            project_description="We want AI-assisted lead qualification and approval workflows.",
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)
        lead_id = lead.id

    mock_draft = GeminiEmailDraftOutput(
        subject="Initial subject from Gemini",
        body_text="Hi Sophia, we would love to discuss your AI automation goals.",
    )
    with patch(
        "app.services.communication_service.generate_personalized_email_draft",
        new=AsyncMock(return_value=(mock_draft, "gemini-2.0-flash")),
    ):
        draft_res = client.post(f"/api/v1/leads/{lead_id}/draft-email", json={})
    assert draft_res.status_code == 201

    approvals = client.get("/api/v1/approvals?status=pending").json()
    assert approvals["total"] == 1
    approval_id = approvals["items"][0]["id"]
    assert approvals["items"][0]["communication"]["subject"] == "Initial subject from Gemini"

    # Security rule: GET cannot approve
    get_attempt = client.get(f"/api/v1/approvals/{approval_id}/approve")
    assert get_attempt.status_code == 405

    # Intentional POST approve with human edits + n8n webhook dispatch
    with patch(
        "app.api.v1.approvals.trigger_n8n_approved_email_send",
        new=AsyncMock(return_value=True),
    ) as mock_n8n_send:
        approve_res = client.post(
            f"/api/v1/approvals/{approval_id}/approve",
            json={
                "reviewed_by": "alex@agencyflow.io",
                "decision_note": "Tightened subject line",
                "edited_subject": "Next steps for your AI automation project",
            },
        )
    assert approve_res.status_code == 200
    assert mock_n8n_send.await_count == 1
    approved = approve_res.json()
    assert approved["status"] == "approved"
    assert approved["reviewed_by"] == "alex@agencyflow.io"
    assert approved["communication"]["status"] == "sending"
    assert approved["communication"]["subject"] == "Next steps for your AI automation project"

    # Double-approve or reject after decision is blocked with 409 Conflict
    replay = client.post(f"/api/v1/approvals/{approval_id}/reject", json={})
    assert replay.status_code == 409


def test_reject_and_expired_approval_guards(api_client):
    client, SessionLocal = api_client
    with SessionLocal() as db:
        _, comm = _create_lead_and_comm(db)
        expired_approval = Approval(
            entity_type="communication",
            entity_id=comm.id,
            communication_id=comm.id,
            status="pending",
            token_hash=hashlib.sha256(b"expired-tok").hexdigest(),
            expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        valid_approval = Approval(
            entity_type="communication",
            entity_id=comm.id,
            communication_id=comm.id,
            status="pending",
            token_hash=hashlib.sha256(b"valid-tok").hexdigest(),
        )
        db.add_all([expired_approval, valid_approval])
        db.commit()
        expired_id = expired_approval.id
        valid_id = valid_approval.id

    # Expired approval returns 410 Gone
    exp_res = client.post(f"/api/v1/approvals/{expired_id}/approve", json={})
    assert exp_res.status_code == 410
    assert client.get(f"/api/v1/approvals/{expired_id}").json()["status"] == "expired"

    # Rejecting valid approval updates both approval and communication
    rej_res = client.post(
        f"/api/v1/approvals/{valid_id}/reject",
        json={"reviewed_by": "manager@agencyflow.io", "decision_note": "Too generic"},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "rejected"
    assert rej_res.json()["communication"]["status"] == "rejected"


def test_n8n_unreachable_on_approve_and_delivery_status_callback(api_client):
    client, SessionLocal = api_client
    with SessionLocal() as db:
        _, comm = _create_lead_and_comm(db)
        approval = Approval(
            entity_type="communication",
            entity_id=comm.id,
            communication_id=comm.id,
            status="pending",
            token_hash=hashlib.sha256(b"tok-n8n-fallback").hexdigest(),
        )
        db.add(approval)
        db.commit()
        approval_id = approval.id
        comm_id = comm.id

    # If n8n is offline, approval still succeeds and communication stays 'approved' for fallback send
    with patch(
        "app.api.v1.approvals.trigger_n8n_approved_email_send",
        new=AsyncMock(return_value=False),
    ):
        res = client.post(f"/api/v1/approvals/{approval_id}/approve", json={})
    assert res.status_code == 200
    assert res.json()["communication"]["status"] == "approved"

    # Delivery callback requires valid X-Webhook-Secret
    unauth = client.post(
        f"/api/v1/internal/communications/{comm_id}/delivery-status",
        json={"status": "sent", "provider_message_id": "<n8n-1>"},
    )
    assert unauth.status_code == 401

    from app.core.config import get_settings

    get_settings.cache_clear()
    secret = get_settings().webhook_secret

    cb = client.post(
        f"/api/v1/internal/communications/{comm_id}/delivery-status",
        headers={"X-Webhook-Secret": secret},
        json={"status": "sent", "provider_message_id": "<n8n-msg-99>"},
    )
    assert cb.status_code == 200
    assert cb.json()["status"] == "sent"
    assert cb.json()["provider_message_id"] == "<n8n-msg-99>"
    assert cb.json()["sent_at"] is not None
