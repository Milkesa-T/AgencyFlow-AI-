"""Add communication_logs table for Phase 2 Feature 2.1."""

from alembic import op
import sqlalchemy as sa

revision = "0002_communication_logs"
down_revision = "0001_initial_leads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "communication_logs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "lead_id",
            sa.String(length=36),
            sa.ForeignKey("leads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("direction", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("recipient_email", sa.String(length=255), nullable=False),
        sa.Column("sender_email", sa.String(length=255), nullable=True),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("body_html", sa.Text(), nullable=True),
        sa.Column("ai_generated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ai_model", sa.String(length=80), nullable=True),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("channel IN ('email')", name="ck_comm_channel_valid"),
        sa.CheckConstraint(
            "direction IN ('outbound', 'inbound')", name="ck_comm_direction_valid"
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'pending_approval', 'approved', 'rejected', 'sending', 'sent', 'failed')",
            name="ck_comm_status_valid",
        ),
    )
    op.create_index(
        "ix_comm_lead_created", "communication_logs", ["lead_id", "created_at"]
    )
    op.create_index("ix_comm_status", "communication_logs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_comm_status", table_name="communication_logs")
    op.drop_index("ix_comm_lead_created", table_name="communication_logs")
    op.drop_table("communication_logs")
