"""Add follow_up_tasks table for Phase 2 Feature 2.10."""

from alembic import op
import sqlalchemy as sa

revision = "0005_follow_up_tasks"
down_revision = "0004_approvals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "follow_up_tasks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "lead_id",
            sa.String(length=36),
            sa.ForeignKey("leads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "communication_id",
            sa.String(length=36),
            sa.ForeignKey("communication_logs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "template_id",
            sa.String(length=36),
            sa.ForeignKey("email_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("sequence_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("channel", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("cancelled_reason", sa.String(length=255), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("channel IN ('email')", name="ck_followup_channel_valid"),
        sa.CheckConstraint(
            "status IN ('scheduled', 'processing', 'completed', 'cancelled', 'skipped', 'failed')",
            name="ck_followup_status_valid",
        ),
        sa.CheckConstraint("sequence_number >= 1", name="ck_followup_sequence_positive"),
    )
    op.create_index("ix_followup_lead_status", "follow_up_tasks", ["lead_id", "status"])
    op.create_index(
        "ix_followup_status_scheduled",
        "follow_up_tasks",
        ["status", "scheduled_for"],
    )


def downgrade() -> None:
    op.drop_index("ix_followup_status_scheduled", table_name="follow_up_tasks")
    op.drop_index("ix_followup_lead_status", table_name="follow_up_tasks")
    op.drop_table("follow_up_tasks")
