import os

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.database import Base  # noqa: E402
from app.models.communication import CommunicationLog  # noqa: E402
from app.models.lead import Lead  # noqa: E402
from app.schemas.communication import CommunicationRead  # noqa: E402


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
