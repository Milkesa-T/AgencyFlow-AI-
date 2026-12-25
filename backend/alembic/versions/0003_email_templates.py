"""Add email_templates table for Phase 2 Feature 2.3."""

from alembic import op
import sqlalchemy as sa

revision = "0003_email_templates"
down_revision = "0002_communication_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_templates",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("slug", sa.String(length=80), nullable=False, unique=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("subject_template", sa.String(length=255), nullable=False),
        sa.Column("body_template", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "category IN ('initial_response', 'follow_up', 'meeting_invite', 'proposal', 'general')",
            name="ck_email_template_category_valid",
        ),
    )
    op.create_index("ix_email_templates_slug", "email_templates", ["slug"])
    op.create_index(
        "ix_email_templates_category_active",
        "email_templates",
        ["category", "is_active"],
    )


def downgrade() -> None:
    op.drop_index("ix_email_templates_category_active", table_name="email_templates")
    op.drop_index("ix_email_templates_slug", table_name="email_templates")
    op.drop_table("email_templates")
