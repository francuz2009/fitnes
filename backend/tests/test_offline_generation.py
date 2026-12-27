from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.schemas.plans import SingleWorkoutRequest
from app.services.agent.parse_notes import extract_limitations_from_text
from app.services import plan_day_service, plan_service, rule_engine, workout_builder_service
from app.services.slot_planner import is_level_allowed, plan_week


def test_planner_does_not_restore_disallowed_pool():
    pool = [{"id": 1, "difficulty_level": "advanced"}]
    assert not is_level_allowed(pool[0], "beginner")
    assert plan_week([], pool, client_level="beginner") is None


def test_planner_is_stable_when_catalog_order_changes():
    day = SimpleNamespace(
        required_groups=["chest"], optional_groups=[], slots=[], label="Грудь",
    )
    pool = [
        {"id": 1, "name": "Жим", "difficulty_level": "beginner",
         "muscle_groups": ["chest"], "movement_pattern": "horizontal_push"},
        {"id": 2, "name": "Разводка", "difficulty_level": "beginner",
         "muscle_groups": ["chest"], "movement_pattern": "fly"},
    ]
    first = plan_week([day], pool, "beginner", iso_count=0)
    second = plan_week([day], list(reversed(pool)), "beginner", iso_count=0)
    assert first[0][0]["items"][0]["exercise"]["id"] == 1
    assert second[0][0]["items"][0]["exercise"]["id"] == 1


def test_empty_planner_result_is_reported(monkeypatch):
    monkeypatch.setattr(plan_service, "plan_week", lambda *args, **kwargs: None)
    monkeypatch.setattr(plan_service, "_client_level", lambda client: "beginner")
    with pytest.raises(ValueError, match="SLOT_PLANNER_EMPTY"):
        plan_service._build_weekly_plan(None, None, None, [], [], 3)


def test_offline_selection_is_unique_and_respects_level():
    pool = [
        {"id": 1, "difficulty_level": "advanced", "muscle_groups": ["chest"]},
        {"id": 2, "difficulty_level": "beginner", "muscle_groups": ["chest"]},
        {"id": 2, "difficulty_level": "beginner", "muscle_groups": ["chest"]},
        {"id": 3, "difficulty_level": "beginner", "muscle_groups": ["back"]},
    ]
    selected = workout_builder_service._select_offline_candidates(pool, "beginner", 4)
    assert [ex["id"] for ex in selected] == [2, 3]


def test_single_workout_uses_catalog_without_llm(monkeypatch):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = SimpleNamespace(
        id=1, fitness_level="beginner", extracted_limitations=[],
    )
    pool = [{
        "id": 2, "name": "Жим", "difficulty_level": "beginner",
        "muscle_groups": ["chest"], "movement_pattern": "horizontal_push",
    }]
    monkeypatch.setattr(workout_builder_service, "get_best_exercises_for_client",
                        lambda *args, **kwargs: (pool, [2]))
    monkeypatch.setattr(workout_builder_service, "get_last_performances_batch",
                        lambda *args: {2: {"weight_kg": 20}})
    monkeypatch.setattr(workout_builder_service, "run_workout_rule_engine",
                        lambda *args: [])
    draft, metadata = workout_builder_service.generate_single_workout(
        1, SingleWorkoutRequest(focus="chest", exercise_count=1), db,
    )
    assert draft.exercises[0].exercise_variant_id == 2
    assert draft.exercises[0].weight_kg == 20
    assert metadata["model"] == "rules-v1"


def test_limitations_preserve_explicit_labels_without_model():
    assert extract_limitations_from_text("  Колено;\n- Плечо\nколено ") == [
        "Колено", "Плечо",
    ]


def test_approval_reports_missing_and_matching_catalog_entries(monkeypatch):
    draft = SimpleNamespace(days=[SimpleNamespace(exercises=[
        SimpleNamespace(exercise_variant_id=1),
        SimpleNamespace(exercise_variant_id=2),
    ])])
    client = SimpleNamespace(extracted_limitations=[" Knee pain "])
    monkeypatch.setattr(rule_engine, "_load_exercises", lambda *args: {
        1: SimpleNamespace(name="Упражнение", contraindications=["knee pain"]),
    })
    issues = rule_engine.blocking_plan_issues(draft, client, None)
    assert len(issues) == 2
    assert "конфликт" in issues[0]
    assert "ID 2" in issues[1]


def test_catalog_conflicts_are_filtered():
    assert rule_engine.has_limitation_conflict(
        {"contraindications": ["knee pain"]}, ["knee pain"],
    )
    assert not rule_engine.has_limitation_conflict({"contraindications": []}, ["knee pain"])


def test_day_regeneration_uses_alternatives_and_preserves_prescription(monkeypatch):
    exercise = {
        "exercise_variant_id": 1, "exercise_name": "Первое", "sets": 3,
        "reps": "8-12", "rest_sec": 120, "intensity_note": "RIR 3",
        "rationale": "Исходное упражнение", "weight_kg": 10,
    }
    plan = SimpleNamespace(
        trainer_id=5, client_id=7, status="edited",
        plan_data={"days": [{"day_of_week": 2, "focus": "Грудь", "exercises": [exercise]}]},
    )
    client = SimpleNamespace(id=7, fitness_level="beginner", extracted_limitations=[])
    row = SimpleNamespace(
        id=1, name="Первое", primary_muscles=["chest"], variant_context={},
        movement_pattern="horizontal_push",
    )
    db = MagicMock()
    db.query.side_effect = lambda model: {
        plan_day_service.WeeklyPlan: MagicMock(**{"filter.return_value.first.return_value": plan}),
        plan_day_service.User: MagicMock(**{"filter.return_value.first.return_value": client}),
        plan_day_service.Exercise: MagicMock(**{"filter.return_value.all.return_value": [row]}),
    }[model]
    monkeypatch.setattr(plan_day_service, "get_best_exercises_for_client", lambda *a, **k: ([
        {"id": 2, "name": "Второе", "muscle_groups": ["chest"],
         "movement_pattern": "horizontal_push", "difficulty_level": "beginner"},
    ], [2]))
    monkeypatch.setattr(plan_day_service, "get_last_performances_batch", lambda *a: {})
    monkeypatch.setattr(plan_day_service, "snapshot_version", lambda **kwargs: None)
    data = plan_day_service.regenerate_day_in_plan(1, 0, None, 5, db)
    replacement = data["days"][0]["exercises"][0]
    assert replacement["exercise_variant_id"] == 2
    assert replacement["sets"] == 3
    assert replacement["weight_kg"] is None
