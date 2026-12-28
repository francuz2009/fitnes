"""Дополнить описания распознанных упражнений техникой выполнения.

Revision ID: e4a9b7c2d610
Revises: d7b1a3e6f205
"""
from alembic import op
import sqlalchemy as sa

from app.services.exercise_descriptions_v1 import enrich_description

revision = "e4a9b7c2d610"
down_revision = "d7b1a3e6f205"
branch_labels = None
depends_on = None

exercises = sa.table(
    "exercises",
    sa.column("id", sa.Integer),
    sa.column("name", sa.String),
    sa.column("description", sa.Text),
    sa.column("variant_context", sa.JSON),
)


def upgrade() -> None:
    connection = op.get_bind()
    rows = connection.execute(sa.select(exercises)).mappings().all()
    for row in rows:
        original_name = (row["variant_context"] or {}).get("original_name_en")
        description = enrich_description(row["description"], row["name"], original_name)
        if description != row["description"]:
            connection.execute(
                exercises.update().where(exercises.c.id == row["id"]).values(description=description)
            )


def downgrade() -> None:
    # Сохраняем дополненные тексты и последующие правки пользователей.
    return
