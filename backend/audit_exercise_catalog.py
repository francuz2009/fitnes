"""Локальный отчёт о качестве каталога без изменения записей."""
import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models import Exercise
from app.services.exercise_descriptions_v1 import enrich_description
from app.services.exercise_movement_patterns_v1 import KNOWN_PATTERNS, can_backfill, infer_pattern


def main() -> int:
    counts: Counter[str] = Counter()
    names: Counter[str] = Counter()
    review: list[tuple[int, str]] = []
    try:
        with SessionLocal() as db:
            rows = db.execute(select(
                Exercise.id, Exercise.name, Exercise.description, Exercise.primary_muscles,
                Exercise.movement_pattern, Exercise.variant_context,
            )).all()
            for row in rows:
                counts["Всего"] += 1
                names[" ".join((row.name or "").casefold().split())] += 1
                if not (row.description or "").strip():
                    counts["Без описания"] += 1
                elif not re.search(r"[А-Яа-яЁё]", row.description):
                    counts["Описание без русского текста"] += 1
                if not row.primary_muscles:
                    counts["Без основных мышц"] += 1
                if not row.movement_pattern:
                    counts["Без паттерна движения"] += 1
                elif row.movement_pattern not in KNOWN_PATTERNS:
                    counts["Общий или неизвестный паттерн"] += 1
                context = row.variant_context or {}
                original = context.get("original_name_en")
                if can_backfill(row.movement_pattern, context.get("source")) and infer_pattern(row.name, original):
                    counts["Можно уточнить паттерн"] += 1
                if enrich_description(row.description, row.name, original) != row.description:
                    counts["Можно дополнить техникой"] += 1
                elif not (row.description or "").strip():
                    review.append((row.id, row.name))
    except SQLAlchemyError as error:
        print(f"Не удалось прочитать каталог: {type(error).__name__}")
        return 1
    counts["Повторяющиеся названия"] = sum(n - 1 for name, n in names.items() if name and n > 1)
    for label, count in counts.items():
        print(f"{label} — {count}")
    if review:
        print("Без описания и без распознанной техники, первые 20")
        for exercise_id, name in review[:20]:
            print(f"{exercise_id} — {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
