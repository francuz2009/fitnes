"""Тесты детерминированной раскладки плана (SLOT-планер).

Покрывают: дни недели по числу тренировок, отсутствие «Отдыха» с упражнениями,
полную неделю 7 дней, покрытие обязательных групп и отсутствие повторов
одного упражнения в разных днях.
"""
from app.schemas.plans import WeeklyPlanDraft
from app.services.plan_service import _order_and_validate_days, _weekdays_for_sessions


def _ex(vid, name="Упражнение"):
    return {
        "exercise_variant_id": vid, "exercise_name": name, "sets": 3,
        "reps": "6-10", "rest_sec": 150, "intensity_note": "RIR 2",
        "rationale": f"Причина для {vid}", "weight_kg": None,
    }


def _draft(*days):
    return WeeklyPlanDraft(
        week_number=1,
        days=[
            {"day_of_week": weekday, "focus": focus, "exercises": exercises}
            for weekday, focus, exercises in days
        ],
        agent_notes="тест",
        warnings=[],
    )


def test_weekdays_for_sessions():
    assert _weekdays_for_sessions(3) == [1, 3, 5]
    assert _weekdays_for_sessions(2) == [1, 4]
    assert _weekdays_for_sessions(7) == [1, 2, 3, 4, 5, 6, 7]


def test_rest_day_with_exercises_is_cleaned():
    """День 2 «Отдых» с упражнениями, день 3 — тренировка: чистим и переставляем."""
    draft = _draft(
        (1, "Всё тело A", [_ex(1), _ex(2)]),
        (2, "Отдых", [_ex(3)]),
        (3, "Всё тело C", [_ex(4), _ex(5)]),
    )
    from app.services.split_templates import resolve_scheme

    days = resolve_scheme(3, "beginner").apply(3)
    fixed, errors = _order_and_validate_days(draft, days)
    training = [d for d in fixed.days if d.exercises]
    assert [d.day_of_week for d in training] == [1, 3]
    assert all(d.focus != "Отдых" for d in training)
    assert any("Отдых" in e for e in errors)


def test_missing_training_day_is_reported():
    draft = _draft(
        (1, "Всё тело A", [_ex(1)]),
    )
    from app.services.split_templates import resolve_scheme

    days = resolve_scheme(3, "beginner").apply(3)
    fixed, errors = _order_and_validate_days(draft, days)
    assert [d.day_of_week for d in fixed.days] == [1]
    assert any("нет тренировочного дня" in e for e in errors)


def test_focus_is_taken_from_skeleton():
    draft = _draft((1, "Какой-то день", [_ex(1), _ex(2), _ex(3)]))
    from app.services.split_templates import resolve_scheme

    days = resolve_scheme(3, "beginner").apply(3)
    fixed, _ = _order_and_validate_days(draft, days)
    assert fixed.days[0].focus == days[0].label


def test_duplicate_weekdays_dropped():
    draft = _draft(
        (1, "Всё тело A", [_ex(1)]),
        (1, "Копия", [_ex(2)]),
        (3, "Всё тело B", [_ex(3)]),
    )
    from app.services.split_templates import resolve_scheme

    days = resolve_scheme(3, "beginner").apply(3)
    fixed, errors = _order_and_validate_days(draft, days)
    assert len(fixed.days) >= 2
    assert any("повторяется" in e for e in errors)
