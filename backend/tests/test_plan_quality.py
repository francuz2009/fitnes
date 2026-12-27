from app.schemas.plans import PlannedExercise, TrainingDay, WeeklyPlanDraft
from app.services.plan_quality import build_quality_report
from app.services.split_templates import resolve_scheme


def exercise(variant_id: int) -> PlannedExercise:
    return PlannedExercise(
        exercise_variant_id=variant_id, exercise_name="Упражнение",
        sets=3, reps="8-12", rest_sec=90, intensity_note="RIR 3",
        rationale="Выбрано по правилам",
    )


def test_quality_report_exposes_duplicate_and_missing_sessions():
    draft = WeeklyPlanDraft(
        week_number=1, agent_notes="", warnings=["Проверьте объём"],
        days=[TrainingDay(day_of_week=1, focus="Фулбади", exercises=[exercise(1), exercise(1)])],
    )
    report = build_quality_report(draft, expected_sessions=2)
    checks = {check.code: check.passed for check in report.checks}
    assert report.training_days == 1
    assert report.exercise_count == 2
    assert not checks["session_count"]
    assert not checks["unique_exercises"]
    assert not checks["rule_warnings"]


def test_single_session_uses_full_body_scheme():
    scheme = resolve_scheme(1)
    assert scheme.code == "full_body_1"
    assert len(scheme.apply(1)) == 1
