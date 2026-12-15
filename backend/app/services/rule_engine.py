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
import re

from sqlalchemy.orm import Session

from app.models import Exercise, User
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


# ─── Семантические группы движений ───────────────────────────────────────────
# Ключевое слово в названии → тип движения.
# Используется для ловли «3 жима лёжа в одном дне».
_MOVEMENT_KEYWORDS: dict[str, str] = {
    # жимы (лёжа, стоя, гантелей, штанги, в тренажёре)
    "жим": "жим",
    "press": "жим",
    "bench": "жим",         # "bench press" → жим
    # тяги (штанги, гантели, блока, к лицу)
    "тяга": "тяга",
    "row": "тяга",
    "pulldown": "тяга",
    "pull-up": "подтягивания",
    "pullup": "подтягивания",
    "подтягивания": "подтягивания",
    # приседания (со штангой, в гаке, кубковые)
    "присед": "присед",
    "squat": "присед",
    # выпады
    "выпад": "выпад",
    "lunge": "выпад",
    # отжимания
    "отжимания": "отжимания",
    "push-up": "отжимания",
    "pushup": "отжимания",
    "dip": "отжимания",
    # разводка / бабочка
    "разводка": "разводка",
    "fly": "разводка",
    "бабочка": "разводка",
    "crossover": "разводка",
    # становая / румынская
    "становая": "становая",
    "deadlift": "становая",
    # французский жим / разгибание
    "французский": "французский",
    "pushdown": "французский",
    "extension": "французский",
    # сгибание на бицепс
    "сгибание": "сгибание",
    "curl": "сгибание",
}


def _extract_movement_group(name: str) -> str | None:
    """Определяет тип движения по названию упражнения."""
    name_l = (name or "").lower()
    # Порядок важен: длинные ключи должны проверяться раньше коротких
    for keyword in sorted(_MOVEMENT_KEYWORDS.keys(), key=len, reverse=True):
        if keyword in name_l:
            return _MOVEMENT_KEYWORDS[keyword]
    return None


def _check_semantic_duplicates(
    exercises: list,
    ex_map: dict[int, Exercise],
) -> list[str]:
    """
    Проверяет семантические дубли: несколько упражнений одного типа движения
    (2+ жима, 2+ тяги, 2+ приседа) в одном дне — это одна нагрузка.
    """
    warnings: list[str] = []
    by_group: dict[str, list[str]] = {}

    for ex in exercises:
        name = getattr(ex, "exercise_name", "") or ""
        group = _extract_movement_group(name)
        if not group:
            continue
        by_group.setdefault(group, []).append(name)

    for group, names in by_group.items():
        if len(names) > 1:
            warnings.append(
                f"Семантические дубли (тип '{group}'): {', '.join(names)}. "
                f"Оставьте одно упражнение этого типа и добавьте другое "
                f"(другая мышца / другой паттерн)."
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


def _load_exercises(db: Session, variant_ids: list[int]) -> dict[int, Exercise]:
    if not variant_ids:
        return {}
    rows = db.query(Exercise).filter(Exercise.id.in_(variant_ids)).all()
    return {r.id: r for r in rows}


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
) -> list[str]:
    warnings: list[str] = []
    limitations = client.extracted_limitations or []

    # Правило 1: число тренировочных дней
    if client.weekly_sessions and len(draft.days) != client.weekly_sessions:
        warnings.append(
            f"Несоответствие: клиент запланировал {client.weekly_sessions} тренировок/нед, "
            f"но в плане {len(draft.days)} дней."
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

    # Правило 7: СЕМАНТИЧЕСКИЕ ДУБЛИ (новое)
    for day in draft.days:
        for w in _check_semantic_duplicates(day.exercises, ex_map):
            warnings.append(f"День {day.day_of_week}: {w}")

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