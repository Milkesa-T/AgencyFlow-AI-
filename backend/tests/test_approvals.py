import hashlib
import os

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.database import Base  # noqa: E402
from app.models.approval import Approval  # noqa: E402
from app.models.communication import CommunicationLog  # noqa: E402
from app.models.lead import Lead  # noqa: E402
from app.schemas.approval import ApprovalRead  # noqa: E402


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
