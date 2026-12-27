"""
Перегенерация одного дня тренировки по каталогу.

Только для status in ("draft_ai", "edited"). Approved — запрещено.
Синхронно: подбор выполняется локально.
"""
import logging

from sqlalchemy.orm import Session

from app.models import Exercise, User, WeeklyPlan
from app.schemas.plans import PlannedExercise, TrainingDay
from app.services.performance_service import get_last_performances_batch
from app.services.plan_version_service import snapshot as snapshot_version
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import has_limitation_conflict
from app.services.slot_planner import is_level_allowed
from app.services.split_templates import muscle_groups_from_exercise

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
    Перегенерировать один день плана подбором альтернатив из каталога.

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

    if feedback and feedback.strip():
        raise ValueError(
            "Свободный комментарий требует ручного редактирования дня в режиме без LLM."
        )
    original = current_day.get("exercises") or []
    if not original:
        raise ValueError("Нельзя перегенерировать день без упражнений")
    original_ids = {item["exercise_variant_id"] for item in original}
    rows = db.query(Exercise).filter(Exercise.id.in_(original_ids)).all()
    catalog = {row.id: row for row in rows}
    pools: dict[str, list[dict]] = {}
    selected_ids = set(original_ids)
    exercises: list[PlannedExercise] = []
    for item in original:
        row = catalog.get(item["exercise_variant_id"])
        if row is None:
            raise ValueError("Исходное упражнение отсутствует в каталоге")
        context = row.variant_context or {}
        groups = muscle_groups_from_exercise(
            row.primary_muscles, context.get("secondary_muscles"),
        ) or context.get("muscle_groups") or []
        if not groups:
            raise ValueError(f"Не определена группа для упражнения «{row.name}»")
        group = groups[0]
        if group not in pools:
            pools[group], _ = get_best_exercises_for_client(client, db, focus=group, limit=60)
        candidates = [
            ex for ex in pools[group]
            if ex["id"] not in selected_ids
            and group in (ex.get("muscle_groups") or [])
            and is_level_allowed(ex, client.fitness_level)
            and not has_limitation_conflict(ex, client.extracted_limitations or [])
        ]
        if not candidates:
            raise ValueError(f"Нет альтернативы для группы «{group}»")
        best = min(enumerate(candidates), key=lambda pair: (
            0 if pair[1].get("movement_pattern") == row.movement_pattern else 1,
            pair[0],
        ))[1]
        selected_ids.add(best["id"])
        previous = PlannedExercise.model_validate(item)
        exercises.append(previous.model_copy(update={
            "exercise_variant_id": best["id"],
            "exercise_name": best["name"],
            "weight_kg": None,
            "rationale": "Альтернатива из каталога для той же мышечной группы.",
        }))

    performances = get_last_performances_batch(
        client.id, [ex.exercise_variant_id for ex in exercises], db,
    )
    for ex in exercises:
        ex.weight_kg = (performances.get(ex.exercise_variant_id) or {}).get("weight_kg")
    new_day = TrainingDay(
        day_of_week=current_day.get("day_of_week", day_index + 1),
        focus=current_day.get("focus", "full_body"),
        exercises=exercises,
    )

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
