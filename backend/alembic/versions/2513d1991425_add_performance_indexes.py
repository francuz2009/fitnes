"""add performance indexes

Revision ID: 2513d1991425
Revises: b0d2cbe8843e
Create Date: 2026-12-15 13:06:18.627660

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2513d1991425'
down_revision: Union[str, Sequence[str], None] = 'b0d2cbe8843e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Индексы под реальные запросы приложения:
    # - список клиентов тренера;
    # - планы клиента/тренера с фильтром по статусу и сортировкой по неделе;
    # - комментарии плана;
    # - последнее выполнение упражнения клиентом (DISTINCT ON).
    op.create_index(
        "ix_users_trainer_role", "users", ["trainer_id", "role"], unique=False,
    )
    op.create_index(
        "ix_weekly_plans_client_status_week",
        "weekly_plans",
        ["client_id", "status", "week_start_date"],
        unique=False,
    )
    op.create_index(
        "ix_weekly_plans_trainer_week",
        "weekly_plans",
        ["trainer_id", "week_start_date"],
        unique=False,
    )
    op.create_index(
        "ix_plan_comments_plan_created",
        "plan_comments",
        ["plan_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_client_performance_logs_client_variant_performed",
        "client_performance_logs",
        ["client_id", "exercise_variant_id", "performed_at"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_client_performance_logs_client_variant_performed",
        table_name="client_performance_logs",
    )
    op.drop_index("ix_plan_comments_plan_created", table_name="plan_comments")
    op.drop_index("ix_weekly_plans_trainer_week", table_name="weekly_plans")
    op.drop_index("ix_weekly_plans_client_status_week", table_name="weekly_plans")
    op.drop_index("ix_users_trainer_role", table_name="users")
