# check_import.py — расширенная проверка импорта free-exercise-db
from sqlalchemy import func

from app.database import SessionLocal
from app.models import Exercise, ExerciseMedia
from app.services.retrieval import _matches_focus


def main():
    db = SessionLocal()
    try:
        # 1. Общая статистика
        total = db.query(Exercise).count()
        from_fed = (
            db.query(Exercise)
            .filter(Exercise.variant_context["source"].astext == "free-exercise-db")
            .count()
        )
        translated = (
            db.query(Exercise)
            .filter(Exercise.variant_context["translated"].astext == "true")
            .count()
        )
        media_count = db.query(ExerciseMedia).count()

        print("=" * 60)
        print(f"Всего упражнений:           {total}")
        print(f"Из free-exercise-db:        {from_fed}")
        if from_fed:
            pct = translated / from_fed * 100
            print(f"С переводом:                {translated} ({pct:.0f}%)")
        print(f"Медиа (изображений):        {media_count}")
        print("=" * 60)

        # 2. Первые 10 импортированных
        print("\nПервые 10 упражнений:")
        for ex in (
            db.query(Exercise)
            .filter(Exercise.variant_context["source"].astext == "free-exercise-db")
            .order_by(Exercise.id)
            .limit(10)
        ):
            original = (ex.variant_context or {}).get("original_name_en", "—")
            print(f"\n  [{ex.id}] {ex.name}")
            print(f"      из:      {original}")
            print(f"      мышцы:   {ex.primary_muscles}")
            print(f"      инвентарь: {ex.equipment}")
            print(f"      уровень: {ex.difficulty_level}")

        # 3. Непереведённые (если есть)
        untranslated = (
            db.query(Exercise)
            .filter(
                Exercise.variant_context["source"].astext == "free-exercise-db",
                Exercise.variant_context["translated"].astext == "false",
            )
            .all()
        )
        if untranslated:
            print(f"\n⚠️  Непереведённых: {len(untranslated)}")
            for ex in untranslated[:10]:
                original = (ex.variant_context or {}).get("original_name_en", "?")
                print(f"  [{ex.id}] {ex.name}  (из: {original})")
        else:
            print("\n✅ Все импортированные упражнения переведены")

        # 4. Покрытие по фокусам
        print("\nПокрытие по фокусам (retrieval):")
        canonicals = (
            db.query(Exercise).filter(Exercise.is_canonical == True).all()
        )
        for focus in ["chest", "back", "legs", "shoulders", "arms", "core"]:
            count = sum(1 for ex in canonicals if _matches_focus(ex, focus))
            status = "✅" if count >= 10 else ("⚠️ " if count >= 4 else "🔴")
            print(f"  {status} {focus:10s}: {count}")

        # 5. Медиа-пример
        print("\nПримеры медиа:")
        for m in db.query(ExerciseMedia).limit(3).all():
            print(f"  [{m.id}] ex={m.exercise_id} | {m.media_type} | "
                  f"primary={m.is_primary} | {m.url[:70]}")

    finally:
        db.close()


if __name__ == "__main__":
    main()