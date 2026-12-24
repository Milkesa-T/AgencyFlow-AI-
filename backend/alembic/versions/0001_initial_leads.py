"""Initial Phase 1 leads, analyses, and activities tables."""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_leads"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "leads",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True, unique=True),
        sa.Column("dedupe_hash", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("company", sa.String(length=150), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("service_interest", sa.String(length=100), nullable=False),
        sa.Column("budget_range", sa.String(length=60), nullable=False),
        sa.Column("urgency", sa.String(length=40), nullable=False),
        sa.Column("project_description", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=60), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("analysis_status", sa.String(length=40), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("score_breakdown", sa.JSON(), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("assigned_to", sa.String(length=120), nullable=True),
        sa.Column("acknowledgement_sent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("agent_notified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("score >= 0 AND score <= 100", name="ck_leads_score_range"),
    )
    op.create_index("ix_leads_email", "leads", ["email"])
    op.create_index("ix_leads_dedupe_hash", "leads", ["dedupe_hash"])
    op.create_index("ix_leads_email_created", "leads", ["email", "created_at"])
    op.create_index("ix_leads_status_category", "leads", ["status", "category"])

    op.create_table(
        "lead_analyses",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "lead_id",
            sa.String(length=36),
            sa.ForeignKey("leads.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("requested_service", sa.String(length=120), nullable=False),
        sa.Column("budget_tier", sa.String(length=40), nullable=False),
        sa.Column("estimated_budget", sa.Integer(), nullable=True),
        sa.Column("urgency_level", sa.String(length=40), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("key_requirements", sa.JSON(), nullable=False),
        sa.Column("missing_info", sa.JSON(), nullable=False),
        sa.Column("ai_confidence", sa.Float(), nullable=False),
        sa.Column("raw_model", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "ai_confidence >= 0.0 AND ai_confidence <= 1.0",
            name="ck_lead_analyses_confidence_range",
        ),
    )

    op.create_table(
        "lead_activities",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "lead_id",
            sa.String(length=36),
            sa.ForeignKey("leads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_lead_activities_lead_id", "lead_activities", ["lead_id"])


def downgrade() -> None:
    op.drop_index("ix_lead_activities_lead_id", table_name="lead_activities")
    op.drop_table("lead_activities")
    op.drop_table("lead_analyses")
    op.drop_index("ix_leads_status_category", table_name="leads")
    op.drop_index("ix_leads_email_created", table_name="leads")
    op.drop_index("ix_leads_dedupe_hash", table_name="leads")
    op.drop_index("ix_leads_email", table_name="leads")
    op.drop_table("leads")
