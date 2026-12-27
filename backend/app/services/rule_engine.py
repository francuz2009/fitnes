"""
Rule Engine: жёсткая валидация черновика после LLM.
LLM не принимает финальных решений о безопасности — это делает Python.

Правила (недельный план):
  1. Число тренировочных дней == weekly_sessions.
  2. Противоказания (fuzzy-сравнение ограничение↔contra).
  3. Дубли упражнений внутри дня (по variant_id).
  4. AMRAP только для bodyweight.
  5. Упражнение соответствует фокусу дня.
  6. Перетренированность (высокий доп. спорт + >1 интенсивного дня).
  7. СЕМАНТИЧЕСКИЕ ДУБЛИ — 2+ упражнения одного типа движения
     (два жима, две тяги, два приседа).

Правила (разовая тренировка):
  1. Кол-во упражнений.
  2. Дубли по variant_id.
  3. AMRAP только для bodyweight.
  4. Упражнение соответствует фокусу.
  5. Длительность в пределах запроса.
  6. СЕМАНТИЧЕСКИЕ ДУБЛИ.

Rule Engine не мутирует draft — только возвращает warnings.
"""
import logging

from sqlalchemy.orm import Session

from app.models import Exercise, User
from app.services.weight_updater import check_minimum_volume, level_conflicts
from app.schemas import SingleWorkoutDraft, SingleWorkoutRequest, WeeklyPlanDraft

logger = logging.getLogger(__name__)

_MIN_TOKEN = 4


# ─── Синонимы фокусов → мышцы ────────────────────────────────────────────────

FOCUS_MUSCLE_MAP: dict[str, set[str] | None] = {
    "chest": {"chest", "triceps", "грудь", "трицепс", "pectorals", "pecs"},
    "back": {"back", "lats", "спина", "широчайшие", "traps", "rhomboids"},
    "legs": {
        "legs", "quads", "hamstrings", "glutes", "calves",
        "adductors", "abductors",
        "ноги", "бедра", "ягодицы", "квадрицепс", "бицепс бедра",
        "голень", "приводящие", "отводящие",
    },
    "shoulders": {"shoulders", "delts", "deltoids", "плечи", "дельты"},
    "arms": {
        "biceps", "triceps", "forearms",
        "бицепс", "трицепс", "руки", "предплечье",
    },
    "core": {
        "core", "abs", "abdominals", "abdominal",
        "пресс", "кор", "obliques", "косые",
        "lower back", "поясница",
    },
    "full_body": None,
}


# ─── Семантические дубли: по главной мышце + паттерну ───────────────────────
#
# Раньше сравнивались ключевые слова в названии («жим»/«press»…), из-за чего
# ЛЮБЫЕ два «жима» в дне (жим лёжа + жим над головой) считались дублем — это
# противоречит модульному шаблону («день груди: 1 жим + 1 разводка +
# 1 трицепс»). Теперь дубль = упражнения с одной
# ГЛАВНОЙ gross-группой и ОДНИМ паттерном движения (например, две тяги
# горизонтального блока в дне).


_PATTERN_FAMILY = {
    "squat": "squat", "hinge": "hinge", "lunge": "lunge",
    "horizontal_push": "push", "vertical_push": "push", "fly": "fly",
    "horizontal_pull": "pull", "vertical_pull": "pull",
    "curl": "curl", "extension": "extension",
    "crunch": "core", "plank": "core", "rotation": "core", "leg_raise": "core",
    "calf_raise": "calf", "shrug": "shrug", "carry": "carry", "isolation": "isolation",
}


def _movement_pattern_of(ex: Exercise) -> str:
    """Семейство паттерна: «жим лёжа» и «жим над головой» — один тип движения,
    а «приседания» и «подъём на носки» — разные."""
    value = str(getattr(ex, "movement_pattern", "") or "").strip().lower()
    if value in ("", "compound"):
        return "generic"
    return _PATTERN_FAMILY.get(value, value)


def _primary_group_of(ex: Exercise) -> str | None:
    from app.services.split_templates import muscle_groups_from_exercise

    context = getattr(ex, "variant_context", None) or {}
    groups = context.get("muscle_groups") or []
    if not groups:
        groups = muscle_groups_from_exercise(
            getattr(ex, "primary_muscles", None), context.get("secondary_muscles")
        )
    return groups[0] if groups else None


def _check_semantic_duplicates(
    exercises: list,
    ex_map: dict[int, Exercise],
) -> list[str]:
    """
    Дубли одного «эффекта»: одна главная мышца + один паттерн движения
    в одном дне — это повторная нагрузка, а не разнообразие.
    """
    warnings: list[str] = []
    by_key: dict[tuple[str, str], list[str]] = {}
    for ex in exercises:
        ex_obj = ex_map.get(getattr(ex, "exercise_variant_id", None))
        if ex_obj is None:
            continue
        group = _primary_group_of(ex_obj)
        pattern = _movement_pattern_of(ex_obj)
        if not group or pattern == "generic":
            continue
        by_key.setdefault((group, pattern), []).append(
            getattr(ex, "exercise_name", "") or ""
        )

    for (group, pattern), names in by_key.items():
        if len(names) > 1:
            warnings.append(
                f"Дубль нагрузки ({group} · {pattern}): {', '.join(names)}. "
                f"Оставьте одно и добавьте упражнение на другую мышцу или паттерн."
            )
    return warnings


# ─── Утилиты ─────────────────────────────────────────────────────────────────

def _conflicts(lim: str, contraindications: list[str]) -> list[str]:
    lim_l = lim.lower().strip()
    if not lim_l:
        return []
    hits: list[str] = []
    for c in contraindications or []:
        c_l = c.lower().strip()
        if not c_l:
            continue
        if lim_l in c_l or c_l in lim_l:
            hits.append(c)
            continue
        for token in lim_l.split():
            if len(token) >= _MIN_TOKEN and token in c_l:
                hits.append(c)
                break
    return hits


def has_limitation_conflict(exercise: dict, limitations: list[str]) -> bool:
    """Использует те же совпадения ограничений, что и Rule Engine."""
    contraindications = exercise.get("contraindications") or []
    return any(_conflicts(lim, contraindications) for lim in limitations)


def _load_exercises(db: Session, variant_ids: list[int]) -> dict[int, Exercise]:
    if not variant_ids:
        return {}
    rows = db.query(Exercise).filter(Exercise.id.in_(variant_ids)).all()
    return {r.id: r for r in rows}


def blocking_plan_issues(draft: WeeklyPlanDraft, client: User, db: Session) -> list[str]:
    """Проверяет однозначные причины для отказа в утверждении."""
    exercises = [ex for day in draft.days for ex in day.exercises]
    if not exercises:
        return ["В плане нет упражнений."]
    catalog = _load_exercises(db, [ex.exercise_variant_id for ex in exercises])
    limitations = {
        " ".join(lim.casefold().split()) for lim in (client.extracted_limitations or [])
        if lim.strip()
    }
    issues = []
    for ex in exercises:
        entry = catalog.get(ex.exercise_variant_id)
        if entry is None:
            issues.append(f"Упражнение ID {ex.exercise_variant_id} отсутствует в каталоге.")
            continue
        matches = [
            label for label in (entry.contraindications or [])
            if " ".join(label.casefold().split()) in limitations
        ]
        if matches:
            issues.append(f"«{entry.name}»: конфликт с ограничением «{matches[0]}».")
    return list(dict.fromkeys(issues))


def _is_bodyweight_only(ex_obj: Exercise) -> bool:
    equipment = [e.lower().strip() for e in (ex_obj.equipment or [])]
    if not equipment:
        return True
    return all(e in ("bodyweight", "none", "") for e in equipment)


def _find_focus_mismatches(
    exercises: list,
    focus: str,
    ex_map: dict[int, Exercise],
) -> list[tuple[str, list[str]]]:
    required = FOCUS_MUSCLE_MAP.get((focus or "").lower().strip())
    if required is None:
        return []
    mismatches: list[tuple[str, list[str]]] = []
    for ex in exercises:
        ex_obj = ex_map.get(ex.exercise_variant_id)
        if not ex_obj:
            continue
        muscles = [m.lower() for m in (ex_obj.primary_muscles or [])]
        if not (set(muscles) & required):
            mismatches.append((ex.exercise_name, muscles))
    return mismatches


def _check_amrap_bodyweight(
    exercises: list,
    ex_map: dict[int, Exercise],
) -> list[str]:
    warnings: list[str] = []
    for ex in exercises:
        reps = (getattr(ex, "reps", "") or "").strip().upper()
        if "AMRAP" not in reps:
            continue
        ex_obj = ex_map.get(ex.exercise_variant_id)
        if not ex_obj:
            continue
        if not _is_bodyweight_only(ex_obj):
            equipment = ", ".join(ex_obj.equipment or []) or "—"
            warnings.append(
                f"'{ex.exercise_name}': reps='AMRAP' не подходит для упражнения "
                f"с инвентарём ({equipment}). Замените на '8-12' или '10-15'."
            )
    return warnings


# ─── Недельный план ─────────────────────────────────────────────────────────

def run_rule_engine(
    draft: WeeklyPlanDraft,
    client: User,
    db: Session,
    days: list | None = None,
    expected_sessions: int | None = None,
) -> list[str]:
    """
    Проверка недельного черновика.

    `days` — скелет сплита (DayFocus из split_templates). Если передан,
    включаются правила покрытия групп и объёма (ТЗ 3.3 / 9):
      - день плана соответствует дню скелета по порядку;
      - обязательные группы дня покрыты упражнениями;
      - недельный объём на мышцу не ниже минимума.
    """
    warnings: list[str] = []
    limitations = client.extracted_limitations or []

    # Правило 1: число дней тренировок == weekly_sessions
    # (дни отдыха не считаются; ТЗ 3.3: «число тренировочных дней ≤ weekly_sessions»)
    training_days = [d for d in draft.days if getattr(d, "exercises", None)]
    sessions = expected_sessions if expected_sessions is not None else client.weekly_sessions
    if sessions and len(training_days) != sessions:
        warnings.append(
            f"Несоответствие: запланировано {sessions} тренировок/нед, "
            f"но в плане {len(training_days)} тренировочных дней."
        )

    variant_ids = [ex.exercise_variant_id for d in draft.days for ex in d.exercises]
    ex_map = _load_exercises(db, variant_ids)

    # Правило 2: противопоказания
    for day in draft.days:
        for ex in day.exercises:
            ex_obj = ex_map.get(ex.exercise_variant_id)
            if not ex_obj or not ex_obj.contraindications:
                continue
            for lim in limitations:
                hits = _conflicts(lim, ex_obj.contraindications)
                if hits:
                    warnings.append(
                        f"День {day.day_of_week}: упражнение '{ex.exercise_name}' "
                        f"конфликтует с ограничением '{lim}' (contra: {hits[0]})."
                    )
                    break

    # Правило 3: дубли по variant_id
    for day in draft.days:
        ids = [ex.exercise_variant_id for ex in day.exercises]
        dups = {v for v in ids if ids.count(v) > 1}
        if dups:
            warnings.append(
                f"День {day.day_of_week}: дубли упражнений variant_id={sorted(dups)}."
            )

    # Правило 4: AMRAP только для bodyweight
    for day in draft.days:
        for w in _check_amrap_bodyweight(day.exercises, ex_map):
            warnings.append(f"День {day.day_of_week}: {w}")

    # Правило 5: упражнение соответствует фокусу дня
    for day in draft.days:
        for name, muscles in _find_focus_mismatches(day.exercises, day.focus, ex_map):
            warnings.append(
                f"День {day.day_of_week} (фокус '{day.focus}'): '{name}' "
                f"не соответствует фокусу (мышцы: {', '.join(muscles) or '—'})."
            )

    # Правило 6: перетренированность
    if (
        client.additional_sport_intensity == "high"
        and (client.additional_sport_sessions or 0) >= 2
    ):
        high_days = [
            d for d in draft.days
            if any(
                ex.intensity_note and "высок" in ex.intensity_note.lower()
                for ex in d.exercises
            )
        ]
        if len(high_days) > 1:
            warnings.append(
                "У клиента высокий доп. спорт. В плане >1 высокоинтенсивного дня — "
                "риск перетренированности."
            )

    # Правило 7: семантические дубли (одна главная мышца + один паттерн)
    for day in draft.days:
        for w in _check_semantic_duplicates(day.exercises, ex_map):
            warnings.append(f"День {day.day_of_week}: {w}")

    # Правило 8: соответствие скелету сплита и покрытие групп
    if days:
        warnings.extend(_check_against_skeleton(draft, days, ex_map))

    # Правило 9: минимальный недельный объём на мышцу
    groups_by_variant = {
        variant_id: _groups_of_exercise(ex_obj) for variant_id, ex_obj in ex_map.items()
    }
    warnings.extend(check_minimum_volume(
        {"days": [d.model_dump() for d in draft.days]},
        groups_by_variant,
        client.fitness_level.value if hasattr(client.fitness_level, "value") else client.fitness_level,
    ))

    # Правило 10: уровень упражнений vs уровень клиента
    levels = {
        variant_id: (ex_obj.difficulty_level or "intermediate")
        for variant_id, ex_obj in ex_map.items()
    }
    warnings.extend(level_conflicts(
        {"days": [d.model_dump() for d in draft.days]},
        levels,
        client.fitness_level.value if hasattr(client.fitness_level, "value") else client.fitness_level,
    ))

    return warnings


# ─── Скелет сплита: покрытие групп и «не в тему» ─────────────────────────────

_GROUPWORD_TO_MUSCLE = {
    "chest": "chest", "грудь": "chest", "спина": "back", "back": "back",
    "плечи": "shoulders", "shoulders": "shoulders", "ноги": "legs", "legs": "legs",
    "ягодицы": "glutes", "glutes": "glutes", "бицепс": "biceps", "biceps": "biceps",
    "трицепс": "triceps", "triceps": "triceps", "пресс": "abs", "abs": "abs",
    "предплечья": "forearms", "forearms": "forearms",
}


def _groups_of_exercise(ex_obj: Exercise) -> list[str]:
    from app.services.split_templates import muscle_groups_from_exercise

    context = getattr(ex_obj, "variant_context", None) or {}
    groups = muscle_groups_from_exercise(
        getattr(ex_obj, "primary_muscles", None), context.get("secondary_muscles")
    )
    return groups or list(context.get("muscle_groups") or [])


def _check_against_skeleton(
    draft: WeeklyPlanDraft,
    days: list,
    ex_map: dict[int, Exercise],
) -> list[str]:
    """
    Сверяет тренировочные дни с днём скелета:
      - покрытие обязательных групп дня;
      - упражнения вне групп скелета (soft warning).
    """
    warnings: list[str] = []
    training_days = [d for d in draft.days if getattr(d, "exercises", None)]
    # Целевая программа недели: набор слотов по дням (из slot_catalog).
    from app.services.slot_catalog import program_for

    program = program_for(len(training_days))
    if program is not None:
        for day in training_days:
            slots = program.slots_for(day.day_of_week)
            if not slots:
                continue
            expected = {slot.group for slot in slots}
            covered: set[str] = set()
            for ex in day.exercises:
                ex_obj = ex_map.get(ex.exercise_variant_id)
                if ex_obj is not None:
                    covered.update(_groups_of_exercise(ex_obj))
            missing = expected - covered
            if missing:
                warnings.append(
                    f"День {day.day_of_week}: в программе ожидались группы "
                    f"{', '.join(sorted(missing))} — не покрыты."
                )
        return warnings

    # Скелет недели: дни тренировок (в схеме Пн/Ср/Пт и т. п.), без «отдыха».
    skeleton_days = [day for day in days if getattr(day, "required_groups", ())]
    for index, day in enumerate(training_days):
        if index >= len(skeleton_days):
            break
        skeleton = skeleton_days[index]
        allowed_groups = set(skeleton.required_groups) | set(skeleton.optional_groups)
        covered: set[str] = set()
        for ex in day.exercises:
            ex_obj = ex_map.get(ex.exercise_variant_id)
            if ex_obj is None:
                continue
            covered.update(_groups_of_exercise(ex_obj))
        missing = set(skeleton.required_groups) - covered
        if missing:
            warnings.append(
                f"День {day.day_of_week} («{skeleton.label}»): не покрыты группы "
                f"{', '.join(sorted(missing))} — агент не выполнил скелет сплита."
            )
        out_of_scope = covered - allowed_groups
        if out_of_scope and len(out_of_scope) > 1:
            warnings.append(
                f"День {day.day_of_week} («{skeleton.label}»): упражнения вне скелета дня "
                f"({', '.join(sorted(out_of_scope))}) — проверьте, что они уместны."
            )
    return warnings


# ─── Разовая тренировка ─────────────────────────────────────────────────────

def run_workout_rule_engine(
    draft: SingleWorkoutDraft,
    request: SingleWorkoutRequest,
    db: Session,
) -> list[str]:
    warnings: list[str] = []

    ids = [ex.exercise_variant_id for ex in draft.exercises]
    ex_map = _load_exercises(db, ids)

    # Правило 1: кол-во упражнений
    if len(draft.exercises) != request.exercise_count:
        warnings.append(
            f"Запрошено {request.exercise_count} упражнений, "
            f"сгенерировано {len(draft.exercises)}."
        )

    # Правило 2: дубли по variant_id
    dups = {v for v in ids if ids.count(v) > 1}
    if dups:
        warnings.append(f"Дубли упражнений: variant_id={sorted(dups)}.")

    # Правило 3: AMRAP только для bodyweight
    warnings.extend(_check_amrap_bodyweight(draft.exercises, ex_map))

    # Правило 4: упражнение соответствует фокусу
    for name, muscles in _find_focus_mismatches(
        draft.exercises, request.focus, ex_map,
    ):
        warnings.append(
            f"'{name}' не соответствует фокусу '{request.focus}' "
            f"(мышцы: {', '.join(muscles) or '—'}). Замените на упражнение из фокуса."
        )

    # Правило 5: duration
    if request.duration_minutes and draft.estimated_duration_min:
        if draft.estimated_duration_min > request.duration_minutes + 5:
            warnings.append(
                f"Оценка длительности {draft.estimated_duration_min} мин "
                f"превышает запрошенные {request.duration_minutes} мин."
            )

    # Правило 6: СЕМАНТИЧЕСКИЕ ДУБЛИ (новое)
    warnings.extend(_check_semantic_duplicates(draft.exercises, ex_map))

    return warnings
