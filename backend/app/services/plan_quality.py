"""Структурные проверки черновика для последующей оценки тренером."""

from app.schemas.plans import PlanQualityReport, QualityCheck, WeeklyPlanDraft


def build_quality_report(draft: WeeklyPlanDraft, expected_sessions: int) -> PlanQualityReport:
    training_days = [day for day in draft.days if day.exercises]
    count = sum(len(day.exercises) for day in training_days)
    weekdays = [day.day_of_week for day in draft.days]
    unique_exercises = all(
        len({ex.exercise_variant_id for ex in day.exercises}) == len(day.exercises)
        for day in training_days
    )
    checks = [
        QualityCheck(
            code="session_count", passed=len(training_days) == expected_sessions,
            detail=f"Тренировочных дней {len(training_days)}, запрошено {expected_sessions}.",
        ),
        QualityCheck(
            code="weekdays", passed=len(set(weekdays)) == len(weekdays)
            and all(1 <= day <= 7 for day in weekdays),
            detail="Дни недели должны быть уникальны и находиться в диапазоне 1–7.",
        ),
        QualityCheck(
            code="unique_exercises", passed=unique_exercises,
            detail="Внутри одного дня упражнения не должны повторяться.",
        ),
        QualityCheck(
            code="rule_warnings", passed=not draft.warnings,
            detail=f"Замечаний правил: {len(draft.warnings)}. Оцените их перед утверждением.",
        ),
    ]
    return PlanQualityReport(checks=checks, exercise_count=count, training_days=len(training_days))
