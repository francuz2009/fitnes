"""add plan eligibility and mesocycle fields

Revision ID: 9c2a4e7b1f31
Revises: 2513d1991425
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9c2a4e7b1f31"
down_revision: Union[str, Sequence[str], None] = "2513d1991425"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Пригодность упражнения к использованию в генерации плана.
    op.add_column(
        "exercises",
        sa.Column("plan_eligible", sa.Boolean(), nullable=True, server_default=None),
    )
    op.add_column(
        "exercises",
        sa.Column("plan_excluded_reason", sa.String(length=64), nullable=True),
    )
    # Мезоцикл (4-недельный блок): номер недели внутри блока, фаза и темп.
    op.add_column(
        "weekly_plans",
        sa.Column("mesocycle_week", sa.Integer(), nullable=True),
    )
    op.add_column(
        "weekly_plans",
        sa.Column("phase", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "weekly_plans",
        sa.Column("tempo", sa.String(length=32), nullable=True),
    )
    op.create_index(
        "ix_exercises_plan_eligible", "exercises", ["plan_eligible"], unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_exercises_plan_eligible", table_name="exercises")
    op.drop_column("weekly_plans", "tempo")
    op.drop_column("weekly_plans", "phase")
    op.drop_column("weekly_plans", "mesocycle_week")
    op.drop_column("exercises", "plan_excluded_reason")
    op.drop_column("exercises", "plan_eligible")
