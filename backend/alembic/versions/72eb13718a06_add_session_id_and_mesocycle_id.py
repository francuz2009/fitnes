"""add session_id and mesocycle_id

Revision ID: 72eb13718a06
Revises: <ВСТАВЬТЕ_ИЗ_ALEMBIC_CURRENT>
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '72eb13718a06'
down_revision: Union[str, Sequence[str], None] = '9c2a4e7b1f31'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table: str, column: str) -> bool:
    """Проверка: колонка уже есть? (для идемпотентности)"""
    conn = op.get_bind()
    result = conn.execute(sa.text(
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_name = :t AND column_name = :c"
    ), {"t": table, "c": column}).fetchone()
    return result is not None


def _index_exists(index: str) -> bool:
    conn = op.get_bind()
    result = conn.execute(sa.text(
        "SELECT 1 FROM pg_indexes WHERE indexname = :i"
    ), {"i": index}).fetchone()
    return result is not None


def upgrade() -> None:
    # 1. client_performance_logs.session_id
    if not _column_exists('client_performance_logs', 'session_id'):
        op.add_column(
            'client_performance_logs',
            sa.Column('session_id', sa.String(36), nullable=True),
        )
    if not _index_exists('ix_client_performance_logs_session_id'):
        op.create_index(
            'ix_client_performance_logs_session_id',
            'client_performance_logs',
            ['session_id'],
        )

    # 2. weekly_plans.mesocycle_id
    if not _column_exists('weekly_plans', 'mesocycle_id'):
        op.add_column(
            'weekly_plans',
            sa.Column('mesocycle_id', sa.String(36), nullable=True),
        )
    if not _index_exists('ix_weekly_plans_mesocycle_id'):
        op.create_index(
            'ix_weekly_plans_mesocycle_id',
            'weekly_plans',
            ['mesocycle_id'],
        )

    # 3. Backfill mesocycle_id для существующих 4-недельных блоков.
    # Группируем планы одного клиента, у которых week_start_date
    # отличается на ≤ 7 дней (т.е. 4 последовательные недели).
    # Идентификатор группы = md5(client_id || ':' || неделя-якорь),
    # детерминированно и идемпотентно.
    op.execute("""
        WITH grouped AS (
            SELECT
                p.id,
                p.client_id,
                p.week_start_date,
                date_trunc('week', p.week_start_date) AS wk,
                MIN(date_trunc('week', p.week_start_date)) OVER (
                    PARTITION BY p.client_id
                    ORDER BY p.week_start_date
                    ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
                ) AS group_anchor
            FROM weekly_plans p
            WHERE p.mesocycle_id IS NULL
        )
        UPDATE weekly_plans w
        SET mesocycle_id = md5(g.client_id || ':' || g.group_anchor::text)
        FROM grouped g
        WHERE w.id = g.id
          AND g.group_anchor IS NOT NULL
          AND g.week_start_date - g.group_anchor::date <= INTERVAL '21 days'
    """)


def downgrade() -> None:
    if _index_exists('ix_weekly_plans_mesocycle_id'):
        op.drop_index('ix_weekly_plans_mesocycle_id', table_name='weekly_plans')
    if _column_exists('weekly_plans', 'mesocycle_id'):
        op.drop_column('weekly_plans', 'mesocycle_id')

    if _index_exists('ix_client_performance_logs_session_id'):
        op.drop_index(
            'ix_client_performance_logs_session_id',
            table_name='client_performance_logs',
        )
    if _column_exists('client_performance_logs', 'session_id'):
        op.drop_column('client_performance_logs', 'session_id')