from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.routers import plans


def test_delete_rejects_completed_plan(monkeypatch):
    plan = SimpleNamespace(trainer_id=1, plan_data={"completed_days": {"0": {}}})
    monkeypatch.setattr(plans, "_get_plan_or_404", lambda *args: plan)
    db = MagicMock()
    with pytest.raises(HTTPException) as exc:
        plans.delete_plan(3, SimpleNamespace(id=1, role="trainer"), db)
    assert exc.value.status_code == 409
    db.delete.assert_not_called()
    db.commit.assert_not_called()


def test_delete_rejects_other_trainer(monkeypatch):
    plan = SimpleNamespace(trainer_id=2, plan_data={})
    monkeypatch.setattr(plans, "_get_plan_or_404", lambda *args: plan)
    db = MagicMock()
    with pytest.raises(HTTPException) as exc:
        plans.delete_plan(3, SimpleNamespace(id=1, role="trainer"), db)
    assert exc.value.status_code == 403
    db.delete.assert_not_called()


def test_delete_preserves_template_and_performance(monkeypatch):
    plan = SimpleNamespace(trainer_id=1, plan_data={})
    monkeypatch.setattr(plans, "_get_plan_or_404", lambda *args: plan)
    db = MagicMock()
    plans.delete_plan(3, SimpleNamespace(id=1, role="trainer"), db)
    db.query.return_value.filter.return_value.update.assert_called_once()
    assert db.query.return_value.filter.return_value.delete.call_count == 4
    db.delete.assert_called_once_with(plan)
    db.commit.assert_called_once()


def test_delete_rolls_back_on_database_error(monkeypatch):
    plan = SimpleNamespace(trainer_id=1, plan_data={})
    monkeypatch.setattr(plans, "_get_plan_or_404", lambda *args: plan)
    db = MagicMock()
    db.commit.side_effect = SQLAlchemyError()
    with pytest.raises(SQLAlchemyError):
        plans.delete_plan(3, SimpleNamespace(id=1, role="trainer"), db)
    db.rollback.assert_called_once()
