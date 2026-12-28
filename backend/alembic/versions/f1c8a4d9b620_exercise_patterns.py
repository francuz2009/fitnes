"""Уточнить паттерны импортированных упражнений по названиям.

Revision ID: f1c8a4d9b620
Revises: e4a9b7c2d610
"""
from alembic import op
import sqlalchemy as sa

from app.services.exercise_movement_patterns_v1 import can_backfill, infer_pattern

revision = "f1c8a4d9b620"
down_revision = "e4a9b7c2d610"
branch_labels = None
depends_on = None

exercises = sa.table(
    "exercises",
    sa.column("id", sa.Integer),
    sa.column("name", sa.String),
    sa.column("movement_pattern", sa.String),
    sa.column("variant_context", sa.JSON),
)


def upgrade() -> None:
    connection = op.get_bind()
    for row in connection.execute(sa.select(exercises)).mappings().all():
        context = row["variant_context"] or {}
        if not can_backfill(row["movement_pattern"], context.get("source")):
            continue
        pattern = infer_pattern(row["name"], context.get("original_name_en"))
        if pattern:
            connection.execute(
                exercises.update().where(exercises.c.id == row["id"]).values(movement_pattern=pattern)
            )


def downgrade() -> None:
    # Сохраняем уточнённую разметку и последующие ручные изменения.
    return
