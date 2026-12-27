"""Add trainer templates and plan reviews.

Revision ID: c8d2f6a1b904
Revises: a1f4c9d2e7b3
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c8d2f6a1b904"
down_revision = "a1f4c9d2e7b3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "training_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("trainer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("source_plan_id", sa.Integer(), sa.ForeignKey("weekly_plans.id"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("plan_data", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_training_templates_trainer_id", "training_templates", ["trainer_id"])
    op.create_table(
        "plan_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("plan_id", sa.Integer(), sa.ForeignKey("weekly_plans.id"), nullable=False),
        sa.Column("trainer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("edits", sa.String(16), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_plan_reviews_plan_id", "plan_reviews", ["plan_id"])


def downgrade() -> None:
    op.drop_table("plan_reviews")
    op.drop_table("training_templates")
