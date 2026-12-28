"""Добавить цель тренировок и необязательный пол в профиль клиента."""
from alembic import op
import sqlalchemy as sa

revision = "a2e7c9d4b631"
down_revision = "f1c8a4d9b620"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("sex", sa.String(16), nullable=True))
    op.add_column("users", sa.Column("training_goal", sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "training_goal")
    op.drop_column("users", "sex")
