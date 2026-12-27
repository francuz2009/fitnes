from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.routers import training_tools as tools


def user(role="trainer", id=1, trainer_id=None):
    return SimpleNamespace(role=role, id=id, trainer_id=trainer_id)


def draft():
    return {
        "week_number": 2,
        "days": [{
            "day_of_week": 1, "focus": "chest",
            "exercises": [{
                "exercise_variant_id": 7, "exercise_name": "Press", "sets": 3,
                "reps": "8", "rest_sec": 90, "intensity_note": "RIR 2",
                "rationale": "Chest training",
            }],
        }],
        "agent_notes": "", "warnings": [],
    }


def test_client_history_is_scoped():
    db = MagicMock()
    assert tools._client_id(None, user("client", 3), db) == 3
    with pytest.raises(HTTPException) as exc:
        tools._client_id(4, user("client", 3), db)
    assert exc.value.status_code == 403
    db.query.assert_not_called()


def test_trainer_cannot_select_another_client():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = user("client", 3, 9)
    with pytest.raises(HTTPException) as exc:
        tools._client_id(3, user(), db)
    assert exc.value.status_code == 403


def test_template_snapshot_is_independent(monkeypatch):
    data = draft()
    data["completed_days"] = {"0": {"session_id": "old"}}
    plan = SimpleNamespace(id=12, plan_data=data)
    monkeypatch.setattr(tools, "_plan", lambda *args: plan)
    db = MagicMock()
    def refresh(item):
        item.id = 5
        item.created_at = datetime(2027, 1, 1)

    db.refresh.side_effect = refresh
    result = tools.create_template(tools.TemplateCreate(plan_id=12, name="  Test  "), user(), db)
    item = db.add.call_args.args[0]
    assert item.name == "Test"
    assert "completed_days" not in item.plan_data
    data["days"][0]["focus"] = "back"
    assert item.plan_data["days"][0]["focus"] == "chest"
    assert result["source_plan_id"] == 12


def test_apply_rechecks_client_constraints(monkeypatch):
    data = draft()
    template = SimpleNamespace(plan_data=data)
    client = user("client", 3, 1)
    client.fitness_level = "beginner"
    client.extracted_limitations = []
    monkeypatch.setattr(tools, "_template", lambda *args: template)
    monkeypatch.setattr(tools, "_client_id", lambda *args: 3)
    monkeypatch.setattr(tools, "blocking_plan_issues", lambda *args: ["Ограничение"])
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = client
    db.query.return_value.filter.return_value.all.return_value = []
    with pytest.raises(HTTPException) as exc:
        tools.apply_template(4, tools.TemplateApply(client_id=3, week_start_date="2027-01-04"), user(), db)
    assert exc.value.status_code == 422
    db.add.assert_not_called()


def test_apply_creates_draft_and_version(monkeypatch):
    template = SimpleNamespace(plan_data=draft(), name="Шаблон")
    client = user("client", 3, 1)
    client.fitness_level = "beginner"
    client.extracted_limitations = []
    client.weekly_sessions = 1
    monkeypatch.setattr(tools, "_template", lambda *args: template)
    monkeypatch.setattr(tools, "_client_id", lambda *args: 3)
    monkeypatch.setattr(tools, "blocking_plan_issues", lambda *args: [])
    monkeypatch.setattr(tools, "get_last_performances_batch", lambda *args: {})
    monkeypatch.setattr(tools, "run_rule_engine", lambda *args, **kwargs: [])
    version = MagicMock()
    monkeypatch.setattr(tools, "snapshot", version)
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = client
    db.query.return_value.filter.return_value.all.return_value = []
    db.flush.side_effect = lambda: setattr(db.add.call_args.args[0], "id", 42)
    result = tools.apply_template(4, tools.TemplateApply(client_id=3, week_start_date="2027-01-04"), user(), db)
    plan = db.add.call_args.args[0]
    assert result == {"plan_id": 42}
    assert plan.status == "draft_ai"
    assert plan.week_start_date == datetime(2027, 1, 4)
    assert plan.plan_data["week_number"] == 1
    assert template.plan_data["week_number"] == 2
    version.assert_called_once()
    db.commit.assert_called_once()


def test_mesocycle_template_creates_sequential_drafts(monkeypatch):
    source = {"weeks": [
        {"plan_data": draft(), "phase": "calibration", "tempo": "3-0-1-0"},
        {"plan_data": draft(), "phase": "progress", "tempo": "3-0-1-0"},
    ]}
    template = SimpleNamespace(plan_data=source, name="Месяц")
    client = user("client", 3, 1)
    client.fitness_level = "beginner"
    client.extracted_limitations = []
    client.weekly_sessions = 1
    monkeypatch.setattr(tools, "_template", lambda *args: template)
    monkeypatch.setattr(tools, "_client_id", lambda *args: 3)
    monkeypatch.setattr(tools, "blocking_plan_issues", lambda *args: [])
    monkeypatch.setattr(tools, "get_last_performances_batch", lambda *args: {})
    monkeypatch.setattr(tools, "run_rule_engine", lambda *args, **kwargs: [])
    monkeypatch.setattr(tools, "snapshot", MagicMock())
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = client
    db.query.return_value.filter.return_value.all.return_value = []
    db.flush.side_effect = lambda: setattr(
        db.add.call_args.args[0], "id", len(db.add.call_args_list),
    )
    result = tools.apply_template(
        4, tools.TemplateApply(client_id=3, week_start_date="2027-01-04"), user(), db,
    )
    plans = [call.args[0] for call in db.add.call_args_list]
    assert result == {"plan_id": 1, "plan_ids": [1, 2]}
    assert plans[0].mesocycle_id == plans[1].mesocycle_id
    assert plans[0].mesocycle_id is not None
    assert plans[1].week_start_date == datetime(2027, 1, 11)
    assert plans[1].phase == "progress"
    assert plans[1].plan_data["week_number"] == 2
    db.commit.assert_called_once()


def test_review_summary_calculates_metrics():
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(rating=5, edits="none"),
        SimpleNamespace(rating=3, edits="major"),
    ]
    assert tools.review_summary(user(), db) == {
        "reviewed_plans": 2, "average_rating": 4.0, "minor_share": 0.5,
    }


def test_review_validation():
    with pytest.raises(ValidationError):
        tools.ReviewCreate(rating=6, edits="minor")
    with pytest.raises(ValidationError):
        tools.ReviewCreate(rating=4, edits="unknown")
