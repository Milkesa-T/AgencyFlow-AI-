import os
import smtplib
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.communication import CommunicationLog  # noqa: E402
from app.models.lead import Lead  # noqa: E402
from app.services.email_provider import EmailSendResult, SMTPEmailProvider  # noqa: E402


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


@pytest.mark.asyncio
async def test_smtp_provider_success_and_error_handling():
    provider = SMTPEmailProvider()

    mock_server = MagicMock()
    with patch("app.services.email_provider.smtplib.SMTP") as mock_smtp:
        mock_smtp.return_value.__enter__.return_value = mock_server
        result = await provider.send_email(
            to_email="client@example.com",
            from_email="hello@agencyflow.io",
            subject="Hello",
            body_text="Testing SMTP delivery.",
        )

    assert result.success is True
    assert result.provider_message_id is not None
    mock_server.send_message.assert_called_once()

    with patch(
        "app.services.email_provider.smtplib.SMTP",
        side_effect=smtplib.SMTPConnectError(421, "Service unavailable"),
    ):
        err_result = await provider.send_email(
            to_email="client@example.com",
            from_email="hello@agencyflow.io",
            subject="Hello",
            body_text="Testing SMTP failure.",
        )

    assert err_result.success is False
    assert "SMTPConnectError" in (err_result.error_message or "")


def test_send_blocks_unapproved_and_delivers_approved_email(api_client):
    client, SessionLocal = api_client
    with SessionLocal() as db:
        lead = Lead(
            dedupe_hash="hash-send-test-1",
            name="Marcus Vance",
            email="marcus@example.com",
            service_interest="web_development",
            budget_range="15k_50k",
            urgency="high",
            project_description="Need a custom SaaS dashboard and onboarding portal.",
        )
        db.add(lead)
        db.flush()

        pending_comm = CommunicationLog(
            lead_id=lead.id,
            status="pending_approval",
            recipient_email=lead.email,
            subject="Pending draft",
            body_text="This draft has not been approved yet.",
        )
        approved_comm = CommunicationLog(
            lead_id=lead.id,
            status="approved",
            recipient_email=lead.email,
            subject="Approved welcome email",
            body_text="Hi Marcus, thanks for reaching out!",
        )
        db.add_all([pending_comm, approved_comm])
        db.commit()
        pending_id = pending_comm.id
        approved_id = approved_comm.id

    # 1. Unapproved draft must be blocked
    blocked = client.post(f"/api/v1/communications/{pending_id}/send")
    assert blocked.status_code == 409

    # 2. Approved draft sends cleanly via EmailProvider
    fake_provider = MagicMock()

    async def fake_send(**_kwargs):
        return EmailSendResult(success=True, provider_message_id="<msg-123@agencyflow.local>")

    fake_provider.send_email = fake_send

    with patch(
        "app.services.communication_service.get_email_provider",
        return_value=fake_provider,
    ):
        sent = client.post(f"/api/v1/communications/{approved_id}/send")

    assert sent.status_code == 200
    body = sent.json()
    assert body["status"] == "sent"
    assert body["provider_message_id"] == "<msg-123@agencyflow.local>"
    assert body["sent_at"] is not None

    # 3. Sending an already-sent email is blocked
    already_sent = client.post(f"/api/v1/communications/{approved_id}/send")
    assert already_sent.status_code == 409


def test_send_failure_marks_failed_and_allows_retry(api_client):
    client, SessionLocal = api_client
    with SessionLocal() as db:
        lead = Lead(
            dedupe_hash="hash-send-test-2",
            name="Nina Gomez",
            email="nina@example.com",
            service_interest="ai_automation",
            budget_range="5k_15k",
            urgency="medium",
            project_description="Automating customer intake and follow-up emails.",
        )
        db.add(lead)
        db.flush()
        comm = CommunicationLog(
            lead_id=lead.id,
            status="approved",
            recipient_email=lead.email,
            subject="Retry test email",
            body_text="Testing failure recovery.",
        )
        db.add(comm)
        db.commit()
        comm_id = comm.id

    failing_provider = MagicMock()

    async def fail_send(**_kwargs):
        return EmailSendResult(success=False, error_message="SMTP timeout")

    failing_provider.send_email = fail_send

    with patch(
        "app.services.communication_service.get_email_provider",
        return_value=failing_provider,
    ):
        failed_res = client.post(f"/api/v1/communications/{comm_id}/send")

    assert failed_res.status_code == 200
    assert failed_res.json()["status"] == "failed"
    assert failed_res.json()["error_message"] == "SMTP timeout"

    # Retry succeeds without needing re-approval
    ok_provider = MagicMock()

    async def ok_send(**_kwargs):
        return EmailSendResult(success=True, provider_message_id="<retry-ok@agencyflow.local>")

    ok_provider.send_email = ok_send

    with patch(
        "app.services.communication_service.get_email_provider",
        return_value=ok_provider,
    ):
        retry_res = client.post(f"/api/v1/communications/{comm_id}/send")

    assert retry_res.status_code == 200
    assert retry_res.json()["status"] == "sent"
    assert retry_res.json()["error_message"] is None
