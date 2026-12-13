"""add plan_versions table

Revision ID: b0d2cbe8843e
Revises: 5879791a9a45
Create Date: 2026-12-13 20:50:14.248441

"""
from typing import Sequence, Union
from sqlalchemy.dialects import postgresql
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b0d2cbe8843e'
down_revision: Union[str, Sequence[str], None] = '5879791a9a45'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'plan_versions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('plan_id', sa.Integer(), nullable=False),
        sa.Column('version_number', sa.Integer(), nullable=False),
        sa.Column('status_snapshot', sa.String(), nullable=False),
        sa.Column('plan_data', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('change_source', sa.String(), nullable=False),
        sa.Column('changed_by_user_id', sa.Integer(), nullable=True),
        sa.Column('reason', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['plan_id'], ['weekly_plans.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['changed_by_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('plan_id', 'version_number', name='uq_plan_version_number'),
    )
    op.create_index(op.f('ix_plan_versions_id'), 'plan_versions', ['id'])
    op.create_index(op.f('ix_plan_versions_plan_id'), 'plan_versions', ['plan_id'])
    op.create_index(
        op.f('ix_plan_versions_changed_by_user_id'),
        'plan_versions', ['changed_by_user_id'],
    )
    op.create_index(
        op.f('ix_plan_versions_created_at'),
        'plan_versions', ['created_at'],
    )

    # Backfill: одна v1 для каждого существующего плана.
    # Без этого у старых планов не будет истории для отката.
    op.execute("""
        INSERT INTO plan_versions (
            plan_id, version_number, status_snapshot, plan_data,
            change_source, changed_by_user_id, reason, created_at
        )
        SELECT
            p.id, 1, p.status, p.plan_data,
            'backfill', p.trainer_id, 'initial backfill', p.created_at
        FROM weekly_plans p
        WHERE NOT EXISTS (
            SELECT 1 FROM plan_versions v WHERE v.plan_id = p.id
        )
    """)


def downgrade() -> None:
    op.drop_index(op.f('ix_plan_versions_created_at'), table_name='plan_versions')
    op.drop_index(op.f('ix_plan_versions_changed_by_user_id'), table_name='plan_versions')
    op.drop_index(op.f('ix_plan_versions_plan_id'), table_name='plan_versions')
    op.drop_index(op.f('ix_plan_versions_id'), table_name='plan_versions')
    op.drop_table('plan_versions')
