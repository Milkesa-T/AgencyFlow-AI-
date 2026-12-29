"""Add approvals table for Phase 2 Feature 2.4."""

from alembic import op
import sqlalchemy as sa

revision = "0004_approvals"
down_revision = "0003_email_templates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "approvals",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column(
            "communication_id",
            sa.String(length=36),
            sa.ForeignKey("communication_logs.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("requested_by", sa.String(length=120), nullable=False),
        sa.Column("reviewed_by", sa.String(length=120), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "entity_type IN ('communication', 'proposal')",
            name="ck_approval_entity_type_valid",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired', 'cancelled')",
            name="ck_approval_status_valid",
        ),
    )
    op.create_index("ix_approvals_communication_id", "approvals", ["communication_id"])
    op.create_index("ix_approvals_entity", "approvals", ["entity_type", "entity_id"])
    op.create_index("ix_approvals_status_expires", "approvals", ["status", "expires_at"])


def downgrade() -> None:
    op.drop_index("ix_approvals_status_expires", table_name="approvals")
    op.drop_index("ix_approvals_entity", table_name="approvals")
    op.drop_index("ix_approvals_communication_id", table_name="approvals")
    op.drop_table("approvals")
