"""
Rule Engine: жёсткая валидация черновика после LLM.
LLM не принимает финальных решений о безопасности — это делает Python.
"""
import logging
from sqlalchemy.orm import Session

from app.models import Exercise, User
from app.schemas import SingleWorkoutDraft, SingleWorkoutRequest, WeeklyPlanDraft

logger = logging.getLogger(__name__)

# минимальная длина токена для fuzzy-сравнения ограничений
_MIN_TOKEN = 4


def _conflicts(lim: str, contraindications: list[str]) -> list[str]:
    """
    Проверка конфликта ограничение↔противопоказание с учётом частичного совпадения.
    Пример: lim="боль в левом колене", contra="колено" → конфликт.
    """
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
        # грубая проверка по значимым словам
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


def run_rule_engine(
    draft: WeeklyPlanDraft,
    client: User,
    db: Session,
) -> list[str]:
    warnings: list[str] = []
    limitations = client.extracted_limitations or []

    # ── Правило 1: число тренировочных дней ────────────────────────────────
    if client.weekly_sessions and len(draft.days) != client.weekly_sessions:
        warnings.append(
            f"Несоответствие: клиент запланировал {client.weekly_sessions} тренировок/нед, "
            f"но в плане {len(draft.days)} дней."
        )

    # ── Правило 2: противопоказания (batch) ────────────────────────────────
    variant_ids = [ex.exercise_variant_id for d in draft.days for ex in d.exercises]
    ex_map = _load_exercises(db, variant_ids)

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

    # ── Правило 3: дубли внутри дня ────────────────────────────────────────
    for day in draft.days:
        ids = [ex.exercise_variant_id for ex in day.exercises]
        dups = {v for v in ids if ids.count(v) > 1}
        if dups:
            warnings.append(
                f"День {day.day_of_week}: дубли упражнений variant_id={sorted(dups)}."
            )

    # ── Правило 4: перетренированность ─────────────────────────────────────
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

    return warnings


def run_workout_rule_engine(
    draft: SingleWorkoutDraft,
    request: SingleWorkoutRequest,
    db: Session,
) -> list[str]:
    """Правила для разовой тренировки."""
    warnings: list[str] = []

    # кол-во упражнений
    if len(draft.exercises) != request.exercise_count:
        warnings.append(
            f"Запрошено {request.exercise_count} упражнений, сгенерировано {len(draft.exercises)}."
        )

    # дубли
    ids = [ex.exercise_variant_id for ex in draft.exercises]
    dups = {v for v in ids if ids.count(v) > 1}
    if dups:
        warnings.append(f"Дубли упражнений: variant_id={sorted(dups)}.")

    # duration
    if request.duration_minutes and draft.estimated_duration_min:
        if draft.estimated_duration_min > request.duration_minutes + 5:
            warnings.append(
                f"Оценка длительности {draft.estimated_duration_min} мин "
                f"превышает запрошенные {request.duration_minutes} мин."
            )

    return warnings