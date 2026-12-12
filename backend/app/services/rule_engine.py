"""
Rule Engine: жёсткая валидация черновика плана после генерации LLM.
LLM не принимает финальных решений о безопасности — это делает Python.
"""
from sqlalchemy.orm import Session
from app.models import Exercise, User
from app.schemas import WeeklyPlanDraft


def run_rule_engine(
    draft: WeeklyPlanDraft,
    client: User,
    db: Session,
) -> list[str]:
    """
    Проверяет черновик плана на соответствие жёстким правилам.
    Возвращает список предупреждений (не блокирует план).
    """
    warnings: list[str] = []
    limitations = client.extracted_limitations or []

    # ПРАВИЛО 1: Число тренировочных дней должно равняться weekly_sessions
    if client.weekly_sessions and len(draft.days) != client.weekly_sessions:
        warnings.append(
            f"Несоответствие: клиент запланировал {client.weekly_sessions} тренировок/нед, "
            f"но в плане {len(draft.days)} дней."
        )

    # ПРАВИЛО 2: Проверка противопоказаний (двойная защита после retrieval)
    for day in draft.days:
        for ex in day.exercises:
            ex_obj = db.query(Exercise).filter(Exercise.id == ex.exercise_variant_id).first()
            if ex_obj and ex_obj.contraindications:
                conflicting = [
                    lim for lim in limitations if lim in ex_obj.contraindications
                ]
                if conflicting:
                    warnings.append(
                        f"ВНИМАНИЕ: Упражнение '{ex.exercise_name}' "
                        f"может конфликтовать с ограничением: {', '.join(conflicting)}."
                    )

    # ПРАВИЛО 3: Предупреждение о перетренированности при высоком доп. спорте
    if (
        client.additional_sport_intensity == "high"
        and client.additional_sport_sessions
        and client.additional_sport_sessions >= 2
    ):
        high_intensity_days = [
            day for day in draft.days
            if any(
                ex.intensity_note and "высокая" in ex.intensity_note.lower()
                for ex in day.exercises
            )
        ]
        if len(high_intensity_days) > 1:
            warnings.append(
                "У клиента высокий доп. спорт. В плане более 1 высокоинтенсивного дня — "
                "риск перетренированности. Рекомендуется снизить интенсивность."
            )

    return warnings