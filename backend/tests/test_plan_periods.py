"""
Валидаторы GeneratePlanRequest для трёх периодов.
"""
import pytest
from pydantic import ValidationError

from app.schemas.plans import GeneratePlanRequest, PlanPeriod


def test_single_requires_focus():
    with pytest.raises(ValidationError, match="focus обязателен"):
        GeneratePlanRequest(
            client_id=1, period=PlanPeriod.single, exercise_count=5,
        )


def test_single_requires_exercise_count():
    with pytest.raises(ValidationError, match="exercise_count обязателен"):
        GeneratePlanRequest(
            client_id=1, period=PlanPeriod.single, focus="legs",
        )


def test_single_rejects_weekly_sessions():
    with pytest.raises(ValidationError, match="weekly_sessions не применим"):
        GeneratePlanRequest(
            client_id=1, period=PlanPeriod.single,
            focus="legs", exercise_count=5, weekly_sessions=3,
        )


def test_week_rejects_focus():
    with pytest.raises(ValidationError, match="focus применим только"):
        GeneratePlanRequest(
            client_id=1, period=PlanPeriod.week, focus="legs",
        )


def test_week_accepts_weekly_sessions_override():
    r = GeneratePlanRequest(
        client_id=1, period=PlanPeriod.week, weekly_sessions=4,
    )
    assert r.weekly_sessions == 4


def test_month_accepts_without_override():
    r = GeneratePlanRequest(client_id=1, period=PlanPeriod.month)
    assert r.weekly_sessions is None