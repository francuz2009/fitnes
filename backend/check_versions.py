from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
try:
    cols = db.execute(text(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name='plan_versions' ORDER BY ordinal_position"
    )).fetchall()
    print("plan_versions columns:", [c[0] for c in cols])

    count = db.execute(text("SELECT COUNT(*) FROM plan_versions")).scalar()
    print("backfilled rows:", count)

    versions = db.execute(text(
        "SELECT plan_id, version_number, change_source "
        "FROM plan_versions ORDER BY id DESC LIMIT 5"
    )).fetchall()
    print("last 5:", versions)
finally:
    db.close()