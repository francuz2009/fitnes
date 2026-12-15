# cleanup_old_seed.py
from app.database import SessionLocal
from app.models import Exercise, ExerciseMedia

db = SessionLocal()
try:
    # Удаляем упражнения БЕЗ source=free-exercise-db (старый seed)
    old = (
        db.query(Exercise)
        .filter(
            (Exercise.variant_context["source"].astext != "free-exercise-db")
            | Exercise.variant_context["source"].astext.is_(None)
        )
        .filter(Exercise.id <= 22)  # только старые
        .all()
    )
    print(f"Удаляю {len(old)} старых упражнений...")
    for ex in old:
        db.query(ExerciseMedia).filter(ExerciseMedia.exercise_id == ex.id).delete()
        db.delete(ex)
    db.commit()
    print(f"Осталось: {db.query(Exercise).count()}")
finally:
    db.close()