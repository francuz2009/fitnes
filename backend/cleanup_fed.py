# cleanup_fed.py
from app.database import SessionLocal
from app.models import Exercise, ExerciseMedia

db = SessionLocal()
try:
    bad = (
        db.query(Exercise)
        .filter(Exercise.variant_context["source"].astext == "free-exercise-db")
        .all()
    )
    print(f"Удаляю {len(bad)} упражнений из free-exercise-db...")
    for ex in bad:
        db.query(ExerciseMedia).filter(ExerciseMedia.exercise_id == ex.id).delete()
        db.delete(ex)
    db.commit()
    print(f"Готово. Осталось упражнений всего: {db.query(Exercise).count()}")
finally:
    db.close()