"""add initiated_by_user_id to plan_generation_logs

Revision ID: <АВТО-ID>
Revises: 1ceb2838075e
Create Date: 2026-12-13
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '5879791a9a45'
down_revision: Union[str, Sequence[str], None] = '1ceb2838075e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'plan_generation_logs',
        sa.Column('initiated_by_user_id', sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        'fk_plan_generation_logs_initiated_by_user_id',
        'plan_generation_logs', 'users',
        ['initiated_by_user_id'], ['id'],
        ondelete='SET NULL',
    )
    op.create_index(
        'ix_plan_generation_logs_initiated_by_user_id',
        'plan_generation_logs', ['initiated_by_user_id'],
    )
    # Best-effort backfill для старых записей: инициатор = тренер плана.
    # Это эвристика (фактический инициатор мог быть другой), но лучше, чем NULL
    # в UI аудита. Для записей, созданных после этой миграции, значение точное.
    op.execute("""
        UPDATE plan_generation_logs l
        SET initiated_by_user_id = p.trainer_id
        FROM weekly_plans p
        WHERE l.plan_id = p.id AND l.initiated_by_user_id IS NULL
    """)


def downgrade() -> None:
    op.drop_index(
        'ix_plan_generation_logs_initiated_by_user_id',
        table_name='plan_generation_logs',
    )
    op.drop_constraint(
        'fk_plan_generation_logs_initiated_by_user_id',
        'plan_generation_logs', type_='foreignkey',
    )
    op.drop_column('plan_generation_logs', 'initiated_by_user_id')