"""Allow deleting a template source plan.

Revision ID: d7b1a3e6f205
Revises: c8d2f6a1b904
"""
from alembic import op
import sqlalchemy as sa

revision = "d7b1a3e6f205"
down_revision = "c8d2f6a1b904"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("training_templates_source_plan_id_fkey", "training_templates", type_="foreignkey")
    op.alter_column("training_templates", "source_plan_id", existing_type=sa.Integer(), nullable=True)
    op.create_foreign_key(
        "training_templates_source_plan_id_fkey", "training_templates", "weekly_plans",
        ["source_plan_id"], ["id"], ondelete="SET NULL",
    )


def downgrade() -> None:
    count = op.get_bind().execute(sa.text(
        "SELECT count(*) FROM training_templates WHERE source_plan_id IS NULL"
    )).scalar()
    if count:
        raise RuntimeError("Cannot downgrade while templates have no source plan")
    op.drop_constraint("training_templates_source_plan_id_fkey", "training_templates", type_="foreignkey")
    op.alter_column("training_templates", "source_plan_id", existing_type=sa.Integer(), nullable=False)
    op.create_foreign_key(
        "training_templates_source_plan_id_fkey", "training_templates", "weekly_plans",
        ["source_plan_id"], ["id"],
    )
