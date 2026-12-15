"""
Атомарное редактирование плана тренером после генерации.

Операции:
  - update_exercise:  sets/reps/rest/intensity/weight/rationale
  - delete_exercise:  удалить упражнение из дня
  - replace_exercise: заменить на другой variant из БД
  - add_exercise:     добавить упражнение в день (из БД или создать новое)

Все операции:
  - работают ТОЛЬКО для status in ("draft_ai", "edited");
  - меняют status на "edited";
  - коммитят транзакцию;
  - возвращают обновлённый plan_data.

Approved-план нельзя редактировать — создаётся новый (ТЗ 3.4).
"""
import logging
import re

from sqlalchemy.orm import Session

from app.models import Exercise, WeeklyPlan
from app.schemas.plans import (
    ExerciseAddRequest,
    ExerciseReplaceRequest,
    ExerciseUpdateRequest,
)

logger = logging.getLogger(__name__)

EDITABLE_STATUSES = ("draft_ai", "edited")

# «(ID 4)» в конце названия — LLM иногда добавляет
_NAME_ID_RE = re.compile(r"\s*\(ID\s*\d+\)\s*$", re.IGNORECASE)


def _sanitize_exercise_name(name: str) -> str:
    """Убирает '(ID X)' из названия упражнения."""
    if not name:
        return name
    cleaned = _NAME_ID_RE.sub("", name).strip()
    return cleaned or name


def _load_plan_for_edit(
    plan_id: int, trainer_id: int, db: Session,
) -> WeeklyPlan:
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
    return plan


def _get_day(plan: WeeklyPlan, day_index: int) -> dict:
    days = plan.plan_data.get("days", [])
    if day_index < 0 or day_index >= len(days):
        raise ValueError(
            f"day_index={day_index} вне диапазона (в плане {len(days)} дней)"
        )
    return days[day_index]


def _get_exercise(day: dict, ex_index: int) -> dict:
    exs = day.get("exercises", [])
    if ex_index < 0 or ex_index >= len(exs):
        raise ValueError(
            f"exercise_index={ex_index} вне диапазона (в дне {len(exs)} упражнений)"
        )
    return exs[ex_index]


def _fetch_exercise_or_404(variant_id: int, db: Session) -> Exercise:
    ex = db.query(Exercise).filter(Exercise.id == variant_id).first()
    if not ex:
        raise LookupError(f"Упражнение variant_id={variant_id} не найдено в БД")
    return ex


def _mark_edited(plan: WeeklyPlan) -> None:
    plan.status = "edited"


def update_exercise(
    plan_id: int,
    day_index: int,
    ex_index: int,
    data: ExerciseUpdateRequest,
    trainer_id: int,
    db: Session,
) -> dict:
    plan = _load_plan_for_edit(plan_id, trainer_id, db)
    day = _get_day(plan, day_index)
    ex = _get_exercise(day, ex_index)

    patch = data.model_dump(exclude_unset=True)
    if not patch:
        raise ValueError("Нет полей для обновления")

    ex.update(patch)
    _mark_edited(plan)
    db.commit()
    db.refresh(plan)

    logger.info(
        "plan_edit: update plan_id=%s day=%s ex=%s fields=%s",
        plan_id, day_index, ex_index, list(patch.keys()),
    )
    return plan.plan_data


def delete_exercise(
    plan_id: int,
    day_index: int,
    ex_index: int,
    trainer_id: int,
    db: Session,
) -> dict:
    plan = _load_plan_for_edit(plan_id, trainer_id, db)
    day = _get_day(plan, day_index)
    ex = _get_exercise(day, ex_index)

    day["exercises"].pop(ex_index)
    _mark_edited(plan)
    db.commit()
    db.refresh(plan)

    logger.info(
        "plan_edit: delete plan_id=%s day=%s ex=%s variant_id=%s",
        plan_id, day_index, ex_index, ex.get("exercise_variant_id"),
    )
    return plan.plan_data


def replace_exercise(
    plan_id: int,
    day_index: int,
    ex_index: int,
    data: ExerciseReplaceRequest,
    trainer_id: int,
    db: Session,
) -> dict:
    plan = _load_plan_for_edit(plan_id, trainer_id, db)
    day = _get_day(plan, day_index)
    ex = _get_exercise(day, ex_index)

    new_ex = _fetch_exercise_or_404(data.new_variant_id, db)

    old_variant_id = ex.get("exercise_variant_id")
    ex["exercise_variant_id"] = new_ex.id
    ex["exercise_name"] = _sanitize_exercise_name(new_ex.name)
    if data.reason:
        ex["rationale"] = data.reason

    _mark_edited(plan)
    db.commit()
    db.refresh(plan)

    logger.info(
        "plan_edit: replace plan_id=%s day=%s ex=%s old=%s new=%s",
        plan_id, day_index, ex_index, old_variant_id, new_ex.id,
    )
    return plan.plan_data


def add_exercise(
    plan_id: int,
    day_index: int,
    data: ExerciseAddRequest,
    trainer_id: int,
    db: Session,
) -> dict:
    plan = _load_plan_for_edit(plan_id, trainer_id, db)
    day = _get_day(plan, day_index)

    if data.new_exercise is not None:
        ne = data.new_exercise
        name_clean = _sanitize_exercise_name(ne.name.strip())
        existing = (
            db.query(Exercise)
            .filter(Exercise.name.ilike(name_clean))
            .first()
        )
        if existing:
            ex_obj = existing
        else:
            ex_obj = Exercise(
                name=name_clean[:200],
                description="Создано тренером",
                primary_muscles=[m.lower()[:30] for m in ne.primary_muscles],
                equipment=[e.lower()[:30] for e in ne.equipment],
                difficulty_level=ne.difficulty,
                movement_pattern=ne.movement_pattern,
                contraindications=[],
                is_canonical=True,
                variant_context={
                    "source": "trainer_approved",
                    "created_from_plan_id": plan_id,
                    "created_by_trainer_id": trainer_id,
                },
            )
            db.add(ex_obj)
            db.flush()
            logger.info(
                "add_exercise: created new exercise id=%s name='%s' (plan_id=%s)",
                ex_obj.id, ex_obj.name, plan_id,
            )
    else:
        ex_obj = _fetch_exercise_or_404(data.exercise_variant_id, db)

    existing_ids = {e.get("exercise_variant_id") for e in day.get("exercises", [])}
    if ex_obj.id in existing_ids:
        raise ValueError(f"variant_id={ex_obj.id} уже есть в этом дне")

    day["exercises"].append({
        "exercise_variant_id": ex_obj.id,
        "exercise_name": _sanitize_exercise_name(ex_obj.name),
        "sets": data.sets,
        "reps": data.reps,
        "rest_sec": data.rest_sec,
        "intensity_note": data.intensity_note,
        "rationale": data.rationale or "Добавлено тренером",
        "weight_kg": data.weight_kg,
    })

    _mark_edited(plan)
    db.commit()
    db.refresh(plan)

    logger.info(
        "plan_edit: add plan_id=%s day=%s variant_id=%s (new=%s)",
        plan_id, day_index, ex_obj.id, data.new_exercise is not None,
    )
    return plan.plan_data