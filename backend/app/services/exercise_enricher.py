"""
Обогащение каталога упражнений при утверждении плана.

Идея: тренер — эксперт. Когда он утверждает план, упражнения в нём
прошли человеческую валидацию. Это сигнал «включай в каталог и используй
в следующих генерациях».

Два случая:
  1. Упражнение уже есть в БД с source='ai_generated' и осталось в плане
     → промоутим в source='trainer_approved' (вес в retrieval растёт).
  2. Упражнения нет в БД вовсе (тренер создал из UI или добавил новое)
     → создаём канон с source='trainer_approved'.

Не трогает существующие ручные каноны (source отсутствует или 'manual').
"""
import logging

from sqlalchemy.orm import Session

from app.models import Exercise, WeeklyPlan

logger = logging.getLogger(__name__)


def _extract_variants(plan_data: dict) -> list[dict]:
    """Достаёт уникальные варианты из plan_data."""
    seen: set[int] = set()
    out: list[dict] = []
    for day in plan_data.get("days", []):
        for ex in day.get("exercises", []):
            vid = ex.get("exercise_variant_id")
            if vid and vid not in seen:
                seen.add(vid)
                out.append(ex)
    return out


def enrich_catalog_on_approve(plan_id: int, db: Session) -> dict:
    """
    Вызывать после plan.status='approved' (в approve_plan).
    Возвращает статистику: {promoted: N, created: M, already_manual: K}.
    Не коммитит — caller отвечает.
    """
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        logger.warning("enrich_catalog: plan %s not found", plan_id)
        return {"promoted": 0, "created": 0, "already_manual": 0}

    stats = {"promoted": 0, "created": 0, "already_manual": 0}

    variants = _extract_variants(plan.plan_data)
    variant_ids = [ex.get("exercise_variant_id") for ex in variants if ex.get("exercise_variant_id")]
    # Один SELECT на все упражнения плана вместо N+1.
    exercises_by_id: dict[int, Exercise] = {}
    if variant_ids:
        rows = db.query(Exercise).filter(Exercise.id.in_(variant_ids)).all()
        exercises_by_id = {row.id: row for row in rows}

    for ex_data in variants:
        vid = ex_data.get("exercise_variant_id")
        ex_obj = exercises_by_id.get(vid)

        if not ex_obj:
            logger.warning(
                "enrich_catalog: variant_id=%s not in DB, skip", vid,
            )
            continue

        source = (ex_obj.variant_context or {}).get("source")

        if source == "ai_generated":
            ctx = dict(ex_obj.variant_context or {})
            ctx["source"] = "trainer_approved"
            ctx["approved_by_trainer_plan_id"] = plan_id
            ex_obj.variant_context = ctx
            stats["promoted"] += 1
            logger.info(
                "enrich_catalog: promoted variant_id=%s '%s' ai→trainer_approved",
                vid, ex_obj.name,
            )
        elif source == "trainer_approved":
            stats["already_manual"] += 1
        else:
            # Ручной канон — не трогаем
            stats["already_manual"] += 1

    logger.info(
        "enrich_catalog: plan_id=%s promoted=%d created=%d already_manual=%d",
        plan_id, stats["promoted"], stats["created"], stats["already_manual"],
    )
    return stats
