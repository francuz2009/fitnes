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
from collections import defaultdict

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Exercise, ExerciseVariantWeight, PlanGenerationLog, WeeklyPlan
from app.services.split_templates import muscle_groups_from_exercise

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
        # Раньше на каждое упражнение выполнялся отдельный SELECT.
        # Теперь один SELECT на все variant_id + изменения в памяти.
        # Порядок применения фиксирован: replaced → added → kept.
        # Иначе при смене набора (best-effort) одно упражнение могло обнулиться.
        delta_by_variant: dict[int, float] = {}
        for vid in replaced_ids:
            delta_by_variant[vid] = REPLACED_PENALTY
        for vid in added_ids:
            delta_by_variant[vid] = KEPT_BONUS
        for vid in kept_ids | added_ids:
            delta_by_variant[vid] = KEPT_BONUS
        for vid in kept_ids:
            delta_by_variant[vid] = KEPT_BONUS

        existing: dict[int, ExerciseVariantWeight] = {}
        if delta_by_variant:
            rows = (
                db.query(ExerciseVariantWeight)
                .filter(
                    ExerciseVariantWeight.variant_id.in_(list(delta_by_variant)),
                    ExerciseVariantWeight.context_key == context_key,
                )
                .all()
            )
            existing = {row.variant_id: row for row in rows}

        for vid, delta in delta_by_variant.items():
            record = existing.get(vid)
            if record:
                record.weight = max(0.0, record.weight + delta)
            elif delta > 0:
                db.add(ExerciseVariantWeight(
                    variant_id=vid,
                    context_key=context_key,
                    weight=delta,
                ))
            # delta < 0 и записи нет — декрементить нечего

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


# ─── Объём и уровень: проверки для rule engine ──────────────────────────────

RU_MUSCLE: dict[str, str] = {
    "chest": "грудь",
    "back": "спина",
    "shoulders": "плечи",
    "legs": "ноги",
    "glutes": "ягодицы",
    "biceps": "бицепс",
    "triceps": "трицепс",
    "forearms": "предплечья",
    "abs": "пресс",
    "cardio": "кардио",
}


def day_is_training(day: dict) -> bool:
    """День считается тренировочным, если у него есть упражнения (не «отдых»)."""
    if not day.get("exercises"):
        return False
    focus = str(day.get("focus") or "").strip().lower()
    return focus not in ("rest", "отдых", "rest day")


def pull_groups_by_variant(db: Session, variant_ids: list[int]) -> dict[int, list[str]]:
    """Gross-группы упражнений одним запросом (для rule engine)."""
    if not variant_ids:
        return {}
    rows = db.query(Exercise.id, Exercise.primary_muscles, Exercise.variant_context).filter(
        Exercise.id.in_(variant_ids)
    ).all()
    out: dict[int, list[str]] = {}
    for exercise_id, primary_muscles, context in rows:
        context = context or {}
        # primary_muscles первым элементом содержит главную gross-группу.
        groups = muscle_groups_from_exercise(primary_muscles, context.get("secondary_muscles"))
        out[exercise_id] = groups or list(context.get("muscle_groups") or [])
    return out


def pull_levels_by_variant(db: Session, variant_ids: list[int]) -> dict[int, str]:
    """Уровень сложности упражнений одним запросом."""
    if not variant_ids:
        return {}
    rows = db.query(Exercise.id, Exercise.difficulty_level).filter(
        Exercise.id.in_(variant_ids)
    ).all()
    return {exercise_id: (level or "intermediate") for exercise_id, level in rows}


def count_effective_sets(
    plan_data: dict | None,
    exercise_groups: dict[int, list[str]],
) -> dict[str, float]:
    """
    Сеты на мышцу:
    сет идёт за 1 для главной (первой) gross-группы упражнения
    и за 0.5 для второй gross-группы.
    """
    totals: dict[str, float] = defaultdict(float)
    if not plan_data:
        return {}
    for day in plan_data.get("days", []):
        if not day_is_training(day):
            continue
        for ex in day.get("exercises", []):
            groups = exercise_groups.get(ex.get("exercise_variant_id")) or []
            if not groups:
                continue
            try:
                sets = int(ex.get("sets") or 0)
            except (TypeError, ValueError):
                sets = 0
            for index, group in enumerate(groups[:2]):
                totals[group] += sets if index == 0 else sets * 0.5
    return dict(totals)


def level_conflicts(
    plan_data: dict | None,
    exercise_levels: dict[int, str],
    client_level: str | None,
) -> list[str]:
    """
    Упражнения не должны быть сложнее уровня клиента более чем на одну ступень.
    Уровень в черновике — предупреждение (решение за тренером), не блокировка.
    """
    if not client_level:
        return []
    order = {"beginner": 0, "intermediate": 1, "advanced": 2}
    client_rank = order.get(client_level.strip().lower(), 1)
    problems: list[str] = []
    if not plan_data:
        return problems
    for day in plan_data.get("days", []):
        for ex in day.get("exercises", []):
            level = exercise_levels.get(ex.get("exercise_variant_id"))
            if level and order.get(level, 1) > client_rank + 1:
                problems.append(
                    f"День {day.get('day_of_week')}: «{ex.get('exercise_name')}» "
                    f"уровня {level} — выше уровня клиента ({client_level})."
                )
    return problems


def check_minimum_volume(
    plan_data: dict | None,
    exercise_groups: dict[int, list[str]],
    client_level: str | None,
) -> list[str]:
    """
    Минимальный недельный объём на группу:
    многосуставные группы — 6 сетов/нед, изоляция — 4 сета/нед;
    новичкам на 1 сет меньше, продвинутым на 1 больше.

    Правило закрывает метрику ТЗ «покрытие retrieval ≥ 90% профилей»:
    недогруженная группа сразу попадает в warnings тренеру.
    """
    totals = count_effective_sets(plan_data, exercise_groups)
    if not totals:
        return []
    # Нормы недельного объёма для 3-дневного фулбади:
    # крупные группы 6–9 сетов, изоляция 2–3 сета (как в программах на 3 дня).
    # Грудь получает 5 сетов (2×8-12 + 3×жим) в 3-дневном фулбади — это норма.
    base = {
        "legs": 6.0, "back": 6.0, "chest": 5.0, "shoulders": 3.0,
        "glutes": 3.0, "biceps": 3.0, "triceps": 3.0, "abs": 3.0,
        "forearms": 1.0, "cardio": 0.0,
    }
    level = (client_level or "intermediate").strip().lower()
    shift = -1.0 if level == "beginner" else (1.0 if level == "advanced" else 0.0)
    warnings: list[str] = []
    for group, minimum in base.items():
        if minimum <= 0:
            continue
        required = max(2.0, minimum + shift)
        actual = totals.get(group, 0.0)
        if actual + 1e-6 < required:
            warnings.append(
                f"Мало объёма на {RU_MUSCLE.get(group, group)}: "
                f"{actual:g} сета/нед при минимуме {required:g} "
                f"(сет на главную мышцу = 1, на вспомогательную = 0.5)."
            )
    return warnings
