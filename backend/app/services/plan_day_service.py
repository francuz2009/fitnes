"""
Перегенерация одного дня тренировки через LLM.

Только для status in ("draft_ai", "edited"). Approved — запрещено.
Синхронно: тренер ждёт 15–30 сек, получает обновлённый plan_data.
"""
import logging

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import User, WeeklyPlan
from app.schemas.plans import TrainingDay
from app.services.agent.llm_client import PLAN_OPTIONS, structured_chat
from app.services.agent.prompts import build_day_regenerate_prompt
from app.services.performance_service import get_last_performances_batch
from app.services.plan_version_service import snapshot as snapshot_version
from app.services.retrieval import get_best_exercises_for_client
from app.services.workout_builder_service import (
    _sanitize_exercise_name,
    _sanitize_reps,
)

logger = logging.getLogger(__name__)

EDITABLE_STATUSES = ("draft_ai", "edited")


def regenerate_day_in_plan(
    plan_id: int,
    day_index: int,
    feedback: str | None,
    trainer_id: int,
    db: Session,
) -> dict:
    """
    Перегенерировать один день плана через LLM.

    Возвращает обновлённый plan_data.
    """
    plan = db.query(WeeklyPlan).filter(WeeklyPlan.id == plan_id).first()
    if not plan:
        raise LookupError("План не найден")
    if plan.trainer_id != trainer_id:
        raise PermissionError("Вы не тренер этого клиента")
    if plan.status not in EDITABLE_STATUSES:
        raise ValueError(
            f"План в статусе '{plan.status}' нельзя редактировать. "
            f"Утверждённый план изменяется созданием нового."
        )

    days = (plan.plan_data or {}).get("days", [])
    if day_index < 0 or day_index >= len(days):
        raise ValueError(
            f"day_index={day_index} вне диапазона (в плане {len(days)} дней)"
        )

    current_day = dict(days[day_index])
    client = db.query(User).filter(User.id == plan.client_id).first()
    if not client:
        raise LookupError("Клиент не найден")

    # Retrieval под фокус дня
    focus = current_day.get("focus", "full_body")
    allowed, _ = get_best_exercises_for_client(
        client, db, focus=focus, limit=60,
    )
    if not allowed:
        raise ValueError(f"Нет упражнений для фокуса '{focus}'")

    # Обогатить last_weight (batch)
    ids = [ex["id"] for ex in allowed]
    perf = get_last_performances_batch(client.id, ids, db)
    for ex in allowed:
        p = perf.get(ex["id"])
        if p and p.get("weight_kg"):
            ex["last_weight_kg"] = p["weight_kg"]
            ex["last_reps"] = p.get("reps_done")

    client_profile = {
        "fitness_level": client.fitness_level,
        "extracted_limitations": client.extracted_limitations or [],
        "additional_sport": client.additional_sport,
    }

    prompt = build_day_regenerate_prompt(
        client_profile=client_profile,
        current_day=current_day,
        allowed_exercises=allowed,
        feedback=feedback,
    )

    new_day: TrainingDay = structured_chat(
        prompt=prompt,
        model_cls=TrainingDay,
        model=settings.main_model,
        options=PLAN_OPTIONS,
        max_attempts=2,
    )

    # Сохраняем day_of_week от исходного дня
    new_day.day_of_week = current_day.get("day_of_week", day_index + 1)

    # Санитизация reps и имён
    for ex in new_day.exercises:
        ex.exercise_name = _sanitize_exercise_name(ex.exercise_name)
        cleaned = _sanitize_reps(ex.reps)
        if cleaned:
            ex.reps = cleaned

    # Пересобираем plan_data (SQLAlchemy не отслеживает in-place мутацию JSONB)
    plan_data = dict(plan.plan_data or {})
    days_list = list(plan_data.get("days", []))
    days_list[day_index] = new_day.model_dump()
    plan_data["days"] = days_list
    plan.plan_data = plan_data
    plan.status = "edited"

    snapshot_version(
        plan=plan,
        changed_by_user_id=trainer_id,
        change_source="regenerated",
        db=db,
    )
    db.commit()
    db.refresh(plan)

    logger.info(
        "regenerate_day: plan_id=%s day_index=%s feedback=%s → %d exercises",
        plan_id, day_index, bool(feedback), len(new_day.exercises),
    )
    return plan.plan_data