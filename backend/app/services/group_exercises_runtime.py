"""Временный модуль: разовый дозаполнение primary_muscle_group без переполнения БД."""
import logging

from app.database import SessionLocal
from app.models import Exercise
from app.services.split_templates import muscle_groups_from_exercise

logger = logging.getLogger(__name__)


def ensure_primary_group(db) -> int:
    """Ставит variant_context.muscle_groups_source и primary_muscle_group."""
    rows = db.query(Exercise).all()
    updated = 0
    for exercise in rows:
        context = dict(exercise.variant_context or {})
        if context.get("muscle_groups_source") == "split-templates.v1":
            continue
        groups = muscle_groups_from_exercise(
            exercise.primary_muscles, context.get("secondary_muscles"), context,
        )
        context["muscle_groups"] = groups
        if groups and not context.get("primary_muscle_group"):
            context["primary_muscle_group"] = groups[0]
        exercise.variant_context = context
        updated += 1
    if updated:
        db.commit()
    return updated


if __name__ == "__main__":
    db = SessionLocal()
    print("updated:", ensure_primary_group(db))
    db.close()
