# app/services/weight_updater.py
"""
Flywheel весов: система учится на решениях тренера.

Сигналы при утверждении плана:
  - упражнение было в черновике И осталось в approved → +1.0 (kept, сильный позитив)
  - упражнение добавлено тренером (нет в draft)        → +1.0 (added by trainer)
  - упражнение было в черновике, но заменено/удалено   → -0.5 (rejected, слабый негатив)

Негатив весит 0.5, а не 1.0: тренер может заменить упражнение по
стилистическим причинам (оборудование, разнообразие), а не потому что
оно плохое. Асимметрия снижает шум в весах.

Веса не уходят ниже 0 (GREATEST(0, weight + delta)).
"""
import logging

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import ExerciseVariantWeight, PlanGenerationLog, WeeklyPlan

logger = logging.getLogger(__name__)

KEPT_BONUS = 1.0
REPLACED_PENALTY = -0.5


def _extract_variant_ids(plan_data: dict | None) -> set[int]:
    """Уникальные exercise_variant_id из plan_data (WeeklyPlanDraft.model_dump())."""
    if not plan_data:
        return set()
    return {
        ex.get("exercise_variant_id")
        for day in plan_data.get("days", [])
        for ex in day.get("exercises", [])
        if ex.get("exercise_variant_id")
    }


def _bump_weight(
    variant_id: int,
    client_context_key: str,
    delta: float,
    db: Session,
) -> None:
    """
    Инкрементирует/декрементирует вес. Не коммитит — caller отвечает за коммит.
    Если записи нет и delta < 0 — не создаём (нет истории для декремента).
    """
    record = db.query(ExerciseVariantWeight).filter_by(
        variant_id=variant_id,
        context_key=client_context_key,
    ).first()

    if record:
        record.weight = max(0.0, record.weight + delta)
    elif delta > 0:
        db.add(ExerciseVariantWeight(
            variant_id=variant_id,
            context_key=client_context_key,
            weight=delta,
        ))
    # else: delta < 0 и записи нет — декрементить нечего, пропускаем


def on_plan_approved(plan_id: int, db: Session) -> None:
    """
    Обновляет веса client:<id> при утверждении плана.

    ВНИМАНИЕ:
    - Не идемпотентна. Вызывать один раз на plan_id (роутер вызывает в approve_plan).
    - Коммитит сама. При ошибке — rollback, изменение весов не сохраняется.
      Статус plan при этом уже approved (caller коммитит его раньше) —
      это осознанный дизайн: тренер уже нажал кнопку, откатывать approve нельзя.
    """
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        logger.warning("on_plan_approved: plan %s not found", plan_id)
        return

    context_key = f"client:{plan.client_id}"
    approved_ids = _extract_variant_ids(plan.plan_data)

    log = db.query(PlanGenerationLog).filter_by(plan_id=plan_id).first()
    draft_ids = _extract_variant_ids(log.draft_data) if log else set()

    replaced_ids = draft_ids - approved_ids
    added_ids = approved_ids - draft_ids
    kept_ids = approved_ids & draft_ids

    try:
        # 1. Kept: было в черновике, осталось в approved
        for vid in kept_ids:
            _bump_weight(vid, context_key, KEPT_BONUS, db)

        # 2. Added: тренер добавил вручную (не было в draft)
        for vid in added_ids:
            _bump_weight(vid, context_key, KEPT_BONUS, db)

        # 3. Replaced: было в черновике, тренер заменил/удалил
        for vid in replaced_ids:
            _bump_weight(vid, context_key, REPLACED_PENALTY, db)

        db.commit()

        logger.info(
            "on_plan_approved: plan_id=%s client_id=%s kept=%d added=%d replaced=%d",
            plan_id, plan.client_id, len(kept_ids), len(added_ids), len(replaced_ids),
        )
    except Exception:
        db.rollback()
        logger.exception("on_plan_approved: failed plan_id=%s", plan_id)
        raise


def update_weight_for_client(
    variant_id: int,
    client_id: int,
    db: Session,
    increment: float = 1.0,
) -> None:
    """
    Обновляет вес для разовой тренировки.
    НЕ коммитит — caller (routers/workouts.py) делает один commit в конце.
    """
    _bump_weight(
        variant_id=variant_id,
        client_context_key=f"client:{client_id}",
        delta=increment,
        db=db,
    )


def on_client_negative_feedback(variant_id: int, client_id: int, db: Session) -> None:
    """
    Декрементирует вес, если клиент пожаловался на упражнение.
    Вызывать из обработчика комментариев (когда будет API комментариев).
    НЕ коммитит — caller отвечает за коммит.
    """
    _bump_weight(
        variant_id=variant_id,
        client_context_key=f"client:{client_id}",
        delta=REPLACED_PENALTY,
        db=db,
    )