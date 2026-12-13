"""add prompt_version to plan_generation_logs

Revision ID: <сгенерируется>
Revises: f3194f2c1e84
Create Date: 2026-12-13
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '<сгенерируется>'
down_revision: Union[str, Sequence[str], None] = 'f3194f2c1e84'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Добавляем nullable — чтобы миграция прошла на существующих строках
    op.add_column(
        'plan_generation_logs',
        sa.Column('prompt_version', sa.String(), nullable=True)
    )
    # 2. Backfill для старых записей
    op.execute(
        "UPDATE plan_generation_logs "
        "SET prompt_version = 'legacy' "
        "WHERE prompt_version IS NULL"
    )
    # 3. Теперь можно сделать NOT NULL
    op.alter_column('plan_generation_logs', 'prompt_version', nullable=False)


def downgrade() -> None:
    op.drop_column('plan_generation_logs', 'prompt_version')