# inspect_db.py — что сейчас в БД
from app.database import SessionLocal
from app.models import Exercise

db = SessionLocal()
try:
    exercises = db.query(Exercise).order_by(Exercise.id).all()
    print(f"Всего упражнений: {len(exercises)}\n")
    for ex in exercises:
        ctx = ex.variant_context or {}
        source = ctx.get("source", "—")
        orig = ctx.get("original_name_en", "—")
        print(f"[{ex.id}] {ex.name!r}")
        print(f"    source={source!r}  orig={orig!r}  canonical={ex.is_canonical}")
finally:
    db.close()