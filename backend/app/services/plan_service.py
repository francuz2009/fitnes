import hashlib
import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Exercise, PlanGenerationLog, User, WeeklyPlan
from app.schemas.plans import (
    PlannedExercise,
    SingleWorkoutDraft,
    SingleWorkoutRequest,
    TrainingDay,
    WeeklyPlanDraft,
)
from app.services.agent.llm_client import PLAN_OPTIONS, structured_chat
from app.services.agent.prompts import (
    PROMPT_VERSION,
    _dedupe_pool_by_groups,
    build_plan_prompt,
)
from app.services.comment_service import get_recent_client_comments_for_prompt
from app.services.performance_service import get_last_performances_batch
from app.services.plan_version_service import snapshot as snapshot_version
from app.services.retrieval import get_best_exercises_for_client
from app.services.rule_engine import run_rule_engine
from app.services.split_templates import resolve_scheme, volume_for
from app.services.slot_planner import WEEKDAYS_BY_SESSIONS, plan_week
from app.services.name_normalizer import normalize_exercise_name, short_display_name
from app.services.workout_builder_service import (
    _deduplicate,
    _has_duplicates,
    _sanitize_exercise_name,
    _sanitize_reps,
    generate_single_workout,
)

logger = logging.getLogger(__name__)

# Московское время используется для календарных дат плана: база хранит время
# без зоны, поэтому полдень начала недели считается в локальной зоне.
MOSCOW_TIMEZONE = ZoneInfo("Europe/Moscow")

generation_tasks: dict[str, dict] = {}
_tasks_lock = threading.RLock()
# Месячная генерация — 4 последовательных вызова LLM. 5 минут TTL не хватало:
# задача могла быть удалена из трекера, пока ещё выполнялась.
TASK_TTL_MINUTES = 15

# Ограничение пула упражнений для week/month плана.
# 880 упражнений * ~25 токенов = 22000 токенов → не влезает в num_ctx=6144.
# 40 кандидатов -> ~27 представителей на группу (_dedupe_pool_by_groups).
WEEK_PLAN_RETRIEVAL_LIMIT = 40


# ─── Хелперы ──────────────────────────────────────────────────────────────────

def _start_of_week_offset(weeks: int = 0):
    """
    Понедельник текущей недели, 00:00 локального времени (UTC+3).

    Раньше использовался `datetime.now(timezone.utc)`: начало недели
    получалось 21:59 воскресенья UTC и в UI показывалось следующим днём.
    """
    now_local = datetime.now(MOSCOW_TIMEZONE)
    start = now_local - timedelta(
        days=now_local.weekday(),
        hours=now_local.hour,
        minutes=now_local.minute,
        seconds=now_local.second,
        microseconds=now_local.microsecond,
    )
    return start.replace(tzinfo=None) + timedelta(weeks=weeks)


def _compute_prompt_hash(prompt: str) -> str:
    """SHA-256 финального промпта — для воспроизводимости."""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def _set_task(task_id: str, payload: dict) -> None:
    with _tasks_lock:
        generation_tasks[task_id] = payload


def _patch_task(task_id: str, **fields) -> None:
    with _tasks_lock:
        task = generation_tasks.get(task_id)
        if task is not None:
            task.update(fields)


def _build_client_profile(client: User) -> dict:
    return {
        "fitness_level": client.fitness_level,
        "extracted_limitations": client.extracted_limitations,
        "additional_sport": client.additional_sport,
        "additional_sport_intensity": client.additional_sport_intensity,
        "free_text_notes": client.free_text_notes,
    }


def _enrich_with_last_weights(
    allowed: list[dict], client: User, db: Session,
) -> None:
    """Batch-обогащение последними весами клиента (без N+1)."""
    exercise_ids = [ex["id"] for ex in allowed]
    perf_map = get_last_performances_batch(client.id, exercise_ids, db)
    for ex in allowed:
        p = perf_map.get(ex["id"])
        if p and p.get("weight_kg"):
            ex["last_weight_kg"] = p["weight_kg"]
            ex["last_reps"] = p.get("reps_done")


def _single_to_weekly(single: SingleWorkoutDraft, focus: str) -> WeeklyPlanDraft:
    """Конвертирует SingleWorkoutDraft в WeeklyPlanDraft с одним днём."""
    return WeeklyPlanDraft(
        week_number=1,
        days=[
            TrainingDay(
                day_of_week=1,
                focus=focus,
                exercises=[
                    PlannedExercise(
                        exercise_variant_id=ex.exercise_variant_id,
                        exercise_name=ex.exercise_name,
                        sets=ex.sets,
                        reps=ex.reps,
                        rest_sec=ex.rest_sec,
                        intensity_note=ex.intensity_note,
                        rationale=ex.rationale,
                        weight_kg=ex.weight_kg,
                    )
                    for ex in single.exercises
                ],
            )
        ],
        agent_notes=single.agent_notes,
        warnings=list(single.warnings or []),
    )

def _sanitize_weekly_draft(draft: WeeklyPlanDraft) -> None:
    """Санитизация черновика: reps, дубли, (ID X) в названиях."""
    for day in draft.days:
        for ex in day.exercises:
            # 1. (ID X) в названии
            cleaned_name = _sanitize_exercise_name(ex.exercise_name)
            if cleaned_name != ex.exercise_name:
                logger.info(
                    "sanitize_name: '%s' → '%s'", ex.exercise_name, cleaned_name,
                )
                ex.exercise_name = cleaned_name

            # 2. reps: math.floor → 8-12
            cleaned_reps = _sanitize_reps(ex.reps)
            if cleaned_reps != ex.reps:
                logger.info(
                    "sanitize_reps: '%s' → '%s' (ex='%s', day=%s)",
                    ex.reps, cleaned_reps, ex.exercise_name, day.day_of_week,
                )
                ex.reps = cleaned_reps

        # 3. дедупликация внутри дня
        if _has_duplicates(day.exercises):
            before = len(day.exercises)
            day.exercises = _deduplicate(day.exercises)
            logger.warning(
                "plan_service: day_of_week=%s дедуплицирован %d → %d",
                day.day_of_week, before, len(day.exercises),
            )


def _weekdays_for_sessions(sessions: int) -> list[int]:
    """Настоящие дни недели для N тренировок (3 -> Пн, Ср, Пт; 4 -> Пн/Вт/Чт/Пт)."""
    if sessions >= 7:
        return [1, 2, 3, 4, 5, 6, 7]
    if sessions <= 3:
        step = 2 if sessions == 3 else 3
        return [1 + step * i for i in range(sessions)]
    step = 7 // sessions
    return [1 + step * i for i in range(sessions)]


def _order_and_validate_days(draft: WeeklyPlanDraft, days: list) -> tuple[WeeklyPlanDraft, list[str]]:
    """
    Детерминированная проверка набора дней после LLM.

    Скелет — это реальные дни недели (Пн/Ср/Пт при 3 тренировках), а не первые
    N записей ответа. Модель может поставить упражнения в «Отдых», вернуть
    неполную неделю или перепутать порядок дней, поэтому:
      1) день «Отдых» всегда без упражнений;
      2) тренировочные дни выстраиваются по weekdays из скелета;
      3) недостающие/лишние дни фиксируются в errors и идут тренеру в warnings.
    """
    weekdays = _weekdays_for_sessions(len(days))
    errors: list[str] = []
    rest_focuses = ("отдых", "rest", "rest day")

    training = []
    for day in draft.days:
        if str(day.focus).strip().lower() in rest_focuses:
            if day.exercises:
                errors.append(
                    f"День {day.day_of_week} помечен как «Отдых», но в нём "
                    f"{len(day.exercises)} упражнени(й) — упражнения убраны."
                )
                day.exercises = []
            continue
        training.append(day)

    by_weekday: dict[int, object] = {}
    for day in training:
        if day.day_of_week in by_weekday:
            errors.append(f"День {day.day_of_week} повторяется в плане — лишняя копия убрана.")
            continue
        by_weekday[day.day_of_week] = day
    for weekday in list(by_weekday):
        if weekday < 1 or weekday > 7:
            errors.append(f"День {weekday} вне диапазона недели — удалён.")
            by_weekday.pop(weekday, None)

    result = []
    used = set()
    for weekday, skeleton_day in zip(weekdays, days):
        planned = by_weekday.get(weekday)
        if planned is None:
            # Модель могла перепутать номера дней: берём первую неиспользованную
            # тренировку и закрепляем её за нужным днём недели.
            planned = next((d for d in training if id(d) not in used), None)
        if planned is None:
            errors.append(f"В плане нет тренировочного дня {weekday} («{skeleton_day.label}»).")
            continue
        used.add(id(planned))
        planned.day_of_week = weekday
        planned.focus = skeleton_day.label
        result.append(planned)

    for leftover in training:
        if id(leftover) not in used and leftover not in result:
            errors.append(f"День {leftover.day_of_week} вне скелета недели — удалён.")

    draft.days = result
    return draft, errors


def _check_duplicate_rationales(draft: WeeklyPlanDraft) -> list[str]:
    """Если rationale повторяются — предупреждение тренеру."""
    rationales = [ex.rationale for day in draft.days for ex in day.exercises]
    if len(rationales) != len(set(rationales)):
        return [
            "⚠️ В плане есть одинаковые обоснования (rationale). "
            "Проверьте, что каждое упражнение объяснено отдельно."
        ]
    return []



# ─── Скелет сплита и срез пула ───────────────────────────────────────────────

def _resolve_split(client: User, weekly_sessions: int):
    """Скелет сплита по числу тренировок и уровню клиента (ТЗ 3.3: вход агента)."""
    level = client.fitness_level.value if hasattr(client.fitness_level, "value") else client.fitness_level
    return resolve_scheme(weekly_sessions, level)


def _retrieve_for_split(client: User, db: Session, days: list, limit: int):
    """
    Пул упражнений под скелет недели.

    day_focus в retrieval смотрит ТОЛЬКО первый день — он нужен для одиночной
    тренировки. Для недельного плана берём объединение групп скелета (без
    повторов: в схеме на 6 дней одинаковые дни повторяются).
    """
    from app.services.split_templates import DayFocus

    weekly_groups: list[str] = []
    optional: list[str] = []
    for day in days:
        weekly_groups.extend(g for g in day.required_groups if g not in weekly_groups)
        optional.extend(g for g in day.optional_groups if g not in optional)
    weekly_focus = DayFocus(
        key="week", label="Неделя", required_groups=tuple(weekly_groups),
        optional_groups=tuple(g for g in optional if g not in weekly_groups),
    )
    # Дедупликация по группам (1–2 представителя на группу) сужала пул до
    # ~77 упражнений: в нём не было ни румынской тяги, ни жима ногами, ни
    # верхнего блока, и планёр собирал план из того, что осталось.
    # Сейчас распланировка детерминированная, поэтому пул может быть шире —
    # это нужно, чтобы найти слоты целевой программы.
    allowed, retrieved_ids = get_best_exercises_for_client(
        client, db, limit=limit, day_focus=weekly_focus,
    )
    return allowed, retrieved_ids


def _retrieve_program_pool(client: User, db: Session) -> list[dict]:
    """
    Пул для целевой программы недели.

    Фильтр по группам дня (retrieval scoring) отбрасывает нужные движения,
    если разметка их главной группы ошибочна (например, «Приседания со штангой»
    попали в glutes). Здесь берём все пригодные к плану упражнения и отбираем
    по СМЫСЛУ — `similarity.slot_match_score` по слотам `slot_catalog`.
    """
    from app.services.similarity import slot_match_score
    from app.services.slot_catalog import program_for
    from app.services.retrieval import _group_of

    exercises = db.query(Exercise).filter(Exercise.plan_eligible.isnot(False)).all()
    program = program_for(3)
    if program is None:
        return []

    matched: dict[int, dict] = {}
    for exercise in exercises:
        source = (exercise.variant_context or {}).get("source")
        payload = {
            "id": exercise.id,
            "name": exercise.name,
            "original_name_en": (exercise.variant_context or {}).get("original_name_en"),
            "movement_pattern": exercise.movement_pattern,
            "equipment": exercise.equipment or [],
            "muscle_groups": _group_of(exercise),
            "difficulty_level": exercise.difficulty_level,
            "contraindications": exercise.contraindications or [],
            "source": source,
            # С каких слотов программы упражнение подходит (для раскладки).
            "slot_keys": [],
            "slot_scores": {},
        }
        for slot in program.slots:
            score = slot_match_score(payload, slot)
            if score > 0:
                payload["slot_keys"].append(slot.key)
                payload["slot_scores"][slot.key] = score
        if payload["slot_keys"]:
            matched[exercise.id] = payload
    return list(matched.values())



def _blank_week(weekday_slots: int) -> list:
    """
    Полная неделя 7 дней: тренировочные дни (weekdays скелета) + «Отдых».
    Так тренер сразу видит календарь, а не «3 дня подряд».
    """
    weekdays = _weekdays_for_sessions(weekday_slots)
    return weekdays


# Фазы мезоцикла (4 недели) и параметры по неделям.
MESOCYCLE_PHASES = (
    ("calibration", 3, "Неделя 1 — калибровка: подбери вес на нижнюю границу "
     "каждого диапазона, оставляя в запасе на одно повторение больше, чем потом."),
    ("progress", 2, "Неделя 2: та же нагрузка, добавляй повторения в диапазоне; "
     "на верхней границе — прибавляй вес."),
    ("progress", 2, "Неделя 3: повторяй прогрессию — сначала повторения, потом вес."),
    ("load_progress", 2, "Неделя 4: последняя неделя блока — работай с запасом "
     "2–3 повторения и подводи итог прогресса."),
)


def _build_program_week(
    client: User,
    db: Session,
    pool: list[dict],
    week_index: int = 0,
    weekly_sessions: int = 3,
) -> tuple[WeeklyPlanDraft, list[int], list[str], str] | None:
    """
    Недельный план по целевой программе (слоты `slot_catalog`).

    Каждый слот получает конкретное упражнение из каталога по смыслу
    (группа + паттерн + ключевые слова + инвентарь); параметры — из слота
    (сеты × повторения, RIR, темп, отдых). Возвращает None, если программа
    для этого числа тренировок не задана.
    """
    from app.schemas.plans import PlannedExercise, TrainingDay
    from app.services.similarity import is_canonical_name
    from app.services.slot_catalog import program_for

    program = program_for(weekly_sessions)
    if program is None:
        return None

    phase, rir, phase_note = MESOCYCLE_PHASES[min(week_index, len(MESOCYCLE_PHASES) - 1)]
    level = _client_level(client)
    rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
    client_rank = rank.get(str(level or "intermediate"), 1)

    used: set[int] = set()
    days: list[TrainingDay] = []
    warnings: list[str] = []
    used_ids: list[int] = []

    for weekday in program.days:
        items: list[PlannedExercise] = []
        for slot in program.slots_for(weekday):
            candidates = [
                ex for ex in pool
                if ex["id"] not in used and slot.key in ex.get("slot_keys", [])
            ]
            if not candidates:
                warnings.append(
                    f"День {weekday}: для упражнения «{slot.label}» не нашлось "
                    f"подходящего в каталоге — добавьте его вручную."
                )
                continue
            candidates.sort(key=lambda ex: (
                0 if is_canonical_name(ex, slot) else 1,
                -int(ex.get("slot_scores", {}).get(slot.key, 0)),
                abs(rank.get(str(ex.get("difficulty_level") or "intermediate"), 1) - client_rank),
                len(ex["name"]),
                ex["name"],
            ))
            chosen = candidates[0]
            used.add(chosen["id"])
            used_ids.append(chosen["id"])
            items.append(PlannedExercise(
                exercise_variant_id=chosen["id"],
                exercise_name=chosen["name"],
                sets=slot.sets,
                reps=slot.reps,
                rest_sec=slot.rest_sec,
                # RIR из фазы мезоцикла; темп — из слота программы.
                intensity_note=f"RIR {rir} · темп {slot.tempo} · отдых {slot.rest_sec} с",
                rationale=_rationale_for(chosen, slot.group, slot),
                weight_kg=chosen.get("last_weight_kg"),
            ))
        days.append(TrainingDay(day_of_week=weekday, focus=_weekday_focus(weekday), exercises=items))

    training_weekdays = set(weekday for weekday in program.days)
    for rest_weekday in sorted(set(range(1, 8)) - training_weekdays):
        days.append(TrainingDay(day_of_week=rest_weekday, focus="Отдых", exercises=[]))
    days.sort(key=lambda d: d.day_of_week)

    draft = WeeklyPlanDraft(
        week_number=week_index + 1,
        days=days,
        agent_notes=(
            f"{program.label}, неделя {week_index + 1} из 4. {phase_note} "
            f"Параметры: RIR {rir}, темп 3-0-1-0 (3 с опускание, 0 с пауза в "
            f"растяжении, 1 с подъём, 0 с пауза в сокращении)."
        ),
        warnings=warnings,
    )
    return draft, used_ids, warnings, phase


def _weekday_focus(weekday: int) -> str:
    """День сплита по номеру дня недели (Пн/Ср/Пт для 3 тренировок)."""
    return {1: "Всё тело A", 3: "Всё тело B", 5: "Всё тело C",
            2: "Всё тело B", 4: "Всё тело B", 6: "Всё тело C", 7: "Всё тело A"}[weekday]


def _build_weekly_plan(
    client: User,
    db: Session,
    scheme,
    split_days: list,
    pool: list[dict],
    weekly_sessions: int,
) -> tuple[WeeklyPlanDraft, list[int], list[str], str]:
    """
    Детерминированная раскладка скелета в недельный план (без LLM по раскладке).

    1) plan_week раскладывает пул по слотам дней (группа/паттерн/уровень/repo);
    2) параметры (sets/reps/rest/RIR) берутся из правил объёма по типу слота;
    3) тексты (rationale/intensity_note) собираются детерминированно из данных
       упражнения — без вызова LLM. Для локальной 3B модели это надёжнее,
       чем просить свободный текст на каждое упражнение.
    Возвращает (draft, retrieved_ids, warnings, agent_notes).
    """
    from app.schemas.plans import PlannedExercise, TrainingDay

    # База — по числу обязательных групп дня (2–3), добивка изоляцией
    # до 5–6 рабочих упражнений на день.
    main_slots = min(3, max(2, len(split_days[0].required_groups) if split_days else 3))
    iso_slots = max(2, 5 - main_slots)
    planned, plan_warnings = plan_week(
        split_days, pool, client_level=_client_level(client),
        base_count=main_slots, iso_count=iso_slots,
    )
    warnings: list[str] = list(plan_warnings or [])
    days: list[TrainingDay] = []
    used_ids: list[int] = []
    if planned is None:
        raise ValueError("SLOT_PLANNER_EMPTY: не удалось разложить скелет по каталогу")

    for entry in planned:
        items = []
        for item in entry["items"]:
            exercise = item["exercise"]
            rule = volume_for(_client_level(client), item["kind"])
            rationale = _rationale_for(exercise, item["group"], item["slot"])
            items.append(PlannedExercise(
                exercise_variant_id=exercise["id"],
                exercise_name=short_display_name(
                    exercise.get("name"), exercise.get("equipment"),
                ),
                sets=rule.sets,
                reps=rule.reps,
                rest_sec=rule.rest_sec,
                intensity_note=rule.intensity_note,
                rationale=rationale,
                weight_kg=exercise.get("last_weight_kg"),
            ))
            used_ids.append(exercise["id"])
        days.append(TrainingDay(
            day_of_week=entry["day_of_week"],
            focus=entry["focus"],
            exercises=items,
        ))

    # Полная неделя: дни отдыха тоже в плане (ТЗ 3.1: число тренировочных
    # дней = weekly_sessions, остальное — отдых).
    training_weekdays = {day["day_of_week"] for day in planned}
    for rest_weekday in sorted(set(range(1, 8)) - training_weekdays):
        days.append(TrainingDay(day_of_week=rest_weekday, focus="Отдых", exercises=[]))
    days.sort(key=lambda d: d.day_of_week)

    draft = WeeklyPlanDraft(
        week_number=1,
        days=days,
        agent_notes=(
            f"{scheme.label}: {len(planned)} тренировочных дня по скелету недели "
            f"(остальные — отдых). Группы: "
            f"{', '.join(GROUP_LABELS_RU.get(g, g) for g in scheme.all_groups)}. "
            f"Объём подобран под уровень "
            f"«{_client_level(client) or 'средний'}»."
        ),
        warnings=warnings,
    )
    return draft, used_ids, warnings, draft.agent_notes


def _client_level(client: User) -> str | None:
    value = getattr(client, "fitness_level", None)
    if hasattr(value, "value"):
        return value.value
    return value


GROUP_LABELS_RU = {
    "chest": "грудь", "back": "спина", "shoulders": "плечи",
    "legs": "ноги", "glutes": "ягодицы", "biceps": "бицепс",
    "triceps": "трицепс", "forearms": "предплечья", "abs": "пресс",
    "cardio": "кардио",
}


_GROUP_RU = {
    "chest": "груди", "back": "спины", "shoulders": "плеч", "legs": "ног",
    "glutes": "ягодиц", "biceps": "бицепса", "triceps": "трицепса",
    "forearms": "предплечий", "abs": "пресса", "cardio": "кардио",
}


def _rationale_for(exercise: dict, group: str, slot) -> str:
    """
    Короткое обоснование без выдумывания: группа + фактический паттерн.
    Не совпадает у упражнений с разным паттерном/группой (rule engine проверяет
    повторы rationale).
    """
    pattern_ru = {
        "squat": "приседание", "hinge": "наклон/тяга бедрам", "lunge": "выпад",
        "horizontal_push": "жим", "vertical_push": "жим над головой",
        "horizontal_pull": "тяга", "vertical_pull": "вертикальная тяга",
        "fly": "разводка", "curl": "сгибание", "extension": "разгибание",
        "crunch": "скручивание", "plank": "статика/кор", "rotation": "ротация",
        "calf_raise": "на голень", "shrug": "трапеция", "carry": "переноска",
        "isolation": "изоляция",
    }.get(str(exercise.get("movement_pattern") or ""), "изоляция")
    kind = getattr(slot, "kind", "main")
    what = "базовое движение" if kind == "main" else (
        "второе движение" if kind == "secondary" else "изоляция"
    )
    name = str(exercise.get("name") or "").strip()
    return (
        f"«{name}» — {what} ({pattern_ru}) для развития "
        f"{_GROUP_RU.get(group, group)}"
    )


# ─── Генерация недельного плана ───────────────────────────────────────────────

def generate_plan_task(
    client_id: int,
    task_id: str,
    db_session_factory: Callable[[], Session],
    weekly_sessions_override: int | None = None,
    initiated_by_user_id: int | None = None,
) -> None:
    """Фоновая задача: недельный план (Retrieval → LLM → Rule Engine → Save)."""
    created_at = datetime.now(timezone.utc).isoformat()
    _set_task(
        task_id,
        {
            "status": "processing",
            "progress": "Анализ профиля и Retrieval...",
            "created_at": created_at,
            "period": "week",
            "owner_id": initiated_by_user_id,
        },
    )

    db = db_session_factory()
    try:
        client: User | None = db.query(User).filter(User.id == client_id).first()
        if not client:
            logger.warning(
                "plan_task: client not found, task_id=%s client_id=%s",
                task_id, client_id,
            )
            _patch_task(task_id, status="failed", error="CLIENT_NOT_FOUND", progress=None)
            return

        # 1. Скелет сплита + Retrieval под группы недели
        weekly_sessions = weekly_sessions_override or client.weekly_sessions or 3
        scheme = _resolve_split(client, weekly_sessions)
        split_days = scheme.apply(weekly_sessions)
        allowed, retrieved_ids = _retrieve_for_split(
            client, db, split_days, WEEK_PLAN_RETRIEVAL_LIMIT,
        )
        logger.info(
            "plan_task: task_id=%s client_id=%s retrieved=%d",
            task_id, client_id, len(allowed),
        )
        if not allowed:
            _patch_task(task_id, status="failed", error="NO_ALLOWED_EXERCISES", progress=None)
            logger.warning(
                "plan_task: no allowed exercises, task_id=%s client_id=%s",
                task_id, client_id,
            )
            return

        # 2. Обогащение весами (batch)
        _enrich_with_last_weights(allowed, client, db)

        _patch_task(task_id, progress="Генерация плана ИИ-агентом...")

        # 3. Детерминированная раскладка скелета (без LLM по раскладке)
        previous_comments = get_recent_client_comments_for_prompt(client.id, db)
        prompt = build_plan_prompt(
            client_profile=_build_client_profile(client),
            allowed_exercises=allowed,
            weekly_sessions=weekly_sessions,
            previous_comments=previous_comments,
            scheme=scheme,
            days=split_days,
        )
        prompt_hash = _compute_prompt_hash(prompt)

        _patch_task(task_id, progress="Раскладка упражнений по программе...")
        program_pool = _retrieve_program_pool(client, db)
        built = (
            _build_program_week(
                client, db, program_pool, week_index=0, weekly_sessions=weekly_sessions,
            )
            if program_pool else None
        )
        if built is not None:
            draft, _used_ids, plan_warnings, _phase = built
        else:
            try:
                draft, _used_ids, plan_warnings, _notes = _build_weekly_plan(
                    client, db, scheme, split_days, allowed, weekly_sessions,
                )
            except ValueError as exc:
                _patch_task(task_id, status="failed", error=f"PLAN_LAYOUT_FAILED: {exc}", progress=None)
                logger.exception("plan_task: layout failed task_id=%s", task_id)
                return

        # 4. Rule Engine
        _patch_task(task_id, progress="Проверка Rule Engine...")
        warnings = list(plan_warnings)
        warnings.extend(run_rule_engine(draft, client, db, days=split_days))
        warnings.extend(_check_duplicate_rationales(draft))
        draft.warnings = warnings
        logger.info(
            "plan_task: task_id=%s client_id=%s warnings=%d",
            task_id, client_id, len(warnings or []),
        )

        # 6. Сохранение
        _patch_task(task_id, progress="Сохранение черновика в базу...")
        start_of_week = _start_of_week_offset()

        new_plan = WeeklyPlan(
            client_id=client.id,
            trainer_id=client.trainer_id,
            week_start_date=start_of_week,
            status="draft_ai",
            plan_data=draft.model_dump(),
            ai_model_version=settings.main_model,
            mesocycle_week=1,
            phase="calibration",
            tempo="3-0-1-0",
        )
        db.add(new_plan)
        db.flush()

        db.add(PlanGenerationLog(
            plan_id=new_plan.id,
            initiated_by_user_id=initiated_by_user_id,
            model_version=settings.main_model,
            prompt_version=PROMPT_VERSION,
            prompt_hash=prompt_hash,
            retrieved_exercise_ids=list(retrieved_ids),
            warnings=warnings,
            draft_data=draft.model_dump(),
            approved_data=None,
            diff_stats=None,
        ))
        snapshot_version(
            plan=new_plan,
            changed_by_user_id=initiated_by_user_id,
            change_source="generated",
            db=db,
        )
        db.commit()

        _patch_task(
            task_id,
            status="completed",
            plan_id=new_plan.id,
            period="week",
            progress="Готово!",
        )
        logger.info(
            "plan_task: done task_id=%s plan_id=%s", task_id, new_plan.id,
        )

    except Exception:
        logger.exception("plan_task: failed task_id=%s client_id=%s", task_id, client_id)
        _patch_task(task_id, status="failed", error="GENERATION_ERROR", progress=None)
    finally:
        db.close()


# ─── Генерация одиночной тренировки ──────────────────────────────────────────

def generate_single_plan_task(
    client_id: int,
    task_id: str,
    focus: str,
    exercise_count: int,
    duration_minutes: int | None,
    db_session_factory: Callable[[], Session],
    initiated_by_user_id: int | None = None,
) -> None:
    """Генерация одной тренировки, сохраняемой как WeeklyPlan с одним днём."""
    created_at = datetime.now(timezone.utc).isoformat()
    _set_task(task_id, {
        "status": "processing",
        "progress": "Генерация одиночной тренировки...",
        "created_at": created_at,
        "period": "single",
        "owner_id": initiated_by_user_id,
    })

    db = db_session_factory()
    try:
        client = db.query(User).filter(User.id == client_id).first()
        if not client:
            _patch_task(task_id, status="failed", error="CLIENT_NOT_FOUND", progress=None)
            return

        request = SingleWorkoutRequest(
            focus=focus,
            exercise_count=exercise_count,
            duration_minutes=duration_minutes,
            comments="",
        )

        try:
            single, metadata = generate_single_workout(client_id, request, db)
        except LookupError:
            _patch_task(task_id, status="failed", error="CLIENT_NOT_FOUND", progress=None)
            return
        except ValueError as e:
            _patch_task(task_id, status="failed", error=f"NO_EXERCISES:{e}", progress=None)
            return

        draft = _single_to_weekly(single, focus)

        start_of_week = _start_of_week_offset()

        new_plan = WeeklyPlan(
            client_id=client.id,
            trainer_id=client.trainer_id,
            week_start_date=start_of_week,
            status="draft_ai",
            plan_data=draft.model_dump(),
            ai_model_version=settings.main_model,
        )
        db.add(new_plan)
        db.flush()

        db.add(PlanGenerationLog(
            plan_id=new_plan.id,
            initiated_by_user_id=initiated_by_user_id,
            model_version=settings.main_model,
            prompt_version=PROMPT_VERSION,
            prompt_hash=metadata["prompt_hash"],
            retrieved_exercise_ids=metadata["retrieved_ids"],
            warnings=draft.warnings,
            draft_data=draft.model_dump(),
            approved_data=None,
            diff_stats=None,
        ))
        snapshot_version(
            plan=new_plan,
            changed_by_user_id=initiated_by_user_id,
            change_source="generated",
            db=db,
        )
        db.commit()

        _patch_task(
            task_id,
            status="completed",
            plan_id=new_plan.id,
            period="single",
            progress="Готово!",
        )
        logger.info(
            "single_plan_task: done task_id=%s plan_id=%s", task_id, new_plan.id,
        )
    except Exception:
        logger.exception("single_plan_task: failed task_id=%s", task_id)
        _patch_task(task_id, status="failed", error="GENERATION_ERROR", progress=None)
    finally:
        db.close()


# ─── Генерация месячного плана (4 недели) ────────────────────────────────────

def generate_month_plan_task(
    client_id: int,
    task_id: str,
    weekly_sessions_override: int | None,
    db_session_factory: Callable[[], Session],
    initiated_by_user_id: int | None = None,
) -> None:
    """4 недели последовательно. Каждая — отдельный WeeklyPlan с offset по дате."""
    created_at = datetime.now(timezone.utc).isoformat()
    _set_task(task_id, {
        "status": "processing",
        "progress": "Месячный план: неделя 1/4...",
        "created_at": created_at,
        "period": "month",
        "plan_ids": [],
        "owner_id": initiated_by_user_id,
    })

    db = db_session_factory()
    try:
        client = db.query(User).filter(User.id == client_id).first()
        if not client:
            _patch_task(task_id, status="failed", error="CLIENT_NOT_FOUND", progress=None)
            return

        weekly_sessions = weekly_sessions_override or client.weekly_sessions or 3
        plan_ids: list[int] = []
        today = datetime.now(timezone.utc)

        # Контекст генерации (retrieval, веса, комментарии, промпт) не зависит
        # от номера недели. Раньше он пересчитывался 4 раза — это лишние
        # 4 полных сканирования каталога и 4 запроса весов/комментариев.
        scheme = _resolve_split(client, weekly_sessions)
        split_days = scheme.apply(weekly_sessions)
        allowed, retrieved_ids = _retrieve_for_split(
            client, db, split_days, WEEK_PLAN_RETRIEVAL_LIMIT,
        )
        if not allowed:
            _patch_task(task_id, status="failed", error="NO_ALLOWED_EXERCISES", progress=None)
            return
        _enrich_with_last_weights(allowed, client, db)
        previous_comments = get_recent_client_comments_for_prompt(client.id, db)
        prompt = build_plan_prompt(
            client_profile=_build_client_profile(client),
            allowed_exercises=allowed,
            weekly_sessions=weekly_sessions,
            previous_comments=previous_comments,
            scheme=scheme,
            days=split_days,
        )
        prompt_hash = _compute_prompt_hash(prompt)

        program_pool = _retrieve_program_pool(client, db)
        for week_offset in range(4):
            _patch_task(task_id, progress=f"Месячный план: неделя {week_offset + 1}/4...")

            built = (
                _build_program_week(
                    client, db, program_pool,
                    week_index=week_offset, weekly_sessions=weekly_sessions,
                )
                if program_pool else None
            )
            if built is not None:
                draft, _used_ids, plan_warnings, phase = built
            else:
                try:
                    draft, _used_ids, plan_warnings, _notes = _build_weekly_plan(
                        client, db, scheme, split_days, allowed, weekly_sessions,
                    )
                except ValueError as exc:
                    _patch_task(task_id, status="failed", error=f"PLAN_LAYOUT_FAILED: {exc}", progress=None)
                    logger.exception("month_plan_task: layout failed task_id=%s", task_id)
                    return
                phase = None

            # Rule Engine
            warnings = list(plan_warnings)
            warnings.extend(run_rule_engine(draft, client, db, days=split_days))
            warnings.extend(_check_duplicate_rationales(draft))
            draft.warnings = warnings

            # Сохранение (week_start_date + offset*7)
            start_of_week = _start_of_week_offset(week_offset)
            new_plan = WeeklyPlan(
                client_id=client.id,
                trainer_id=client.trainer_id,
                week_start_date=start_of_week,
                status="draft_ai",
                plan_data=draft.model_dump(),
                ai_model_version=settings.main_model,
                mesocycle_week=week_offset + 1,
                phase=phase or "progress",
                tempo="3-0-1-0",
            )
            db.add(new_plan)
            db.flush()

            db.add(PlanGenerationLog(
                plan_id=new_plan.id,
                initiated_by_user_id=initiated_by_user_id,
                model_version=settings.main_model,
                prompt_version=PROMPT_VERSION,
                prompt_hash=prompt_hash,
                retrieved_exercise_ids=list(retrieved_ids),
                warnings=warnings,
                draft_data=draft.model_dump(),
                approved_data=None,
                diff_stats=None,
            ))
            snapshot_version(
                plan=new_plan,
                changed_by_user_id=initiated_by_user_id,
                change_source="generated",
                db=db,
            )
            db.commit()

            plan_ids.append(new_plan.id)
            _patch_task(task_id, plan_ids=list(plan_ids))

        _patch_task(
            task_id,
            status="completed",
            period="month",
            plan_ids=plan_ids,
            plan_id=plan_ids[0] if plan_ids else None,
            progress="Готово!",
        )
        logger.info(
            "month_plan_task: done task_id=%s plan_ids=%s", task_id, plan_ids,
        )
    except Exception:
        logger.exception("month_plan_task: failed task_id=%s", task_id)
        _patch_task(task_id, status="failed", error="GENERATION_ERROR", progress=None)
    finally:
        db.close()


# ─── TTL-очистка ─────────────────────────────────────────────────────────────

def cleanup_old_tasks() -> int:
    """Удаляет задачи старше TASK_TTL_MINUTES. Вызывается при каждом GET /tasks/{id}."""
    now = datetime.now(timezone.utc)
    to_remove: list[str] = []

    with _tasks_lock:
        for task_id, task in generation_tasks.items():
            created_at_str = task.get("created_at")
            if not created_at_str:
                to_remove.append(task_id)
                continue
            try:
                created_at = datetime.fromisoformat(created_at_str)
                age_min = (now - created_at).total_seconds() / 60
                if age_min > TASK_TTL_MINUTES:
                    to_remove.append(task_id)
            except (ValueError, TypeError):
                to_remove.append(task_id)

        for task_id in to_remove:
            generation_tasks.pop(task_id, None)

    if to_remove:
        logger.info("cleanup_old_tasks: removed %d tasks", len(to_remove))
    return len(to_remove)
