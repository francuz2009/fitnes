"""
Append-only версии: snapshot, skip_if_unchanged, revert создаёт новую,
approved-план не откатывается.
"""
from unittest.mock import MagicMock

import pytest

from app.services import plan_version_service as pvs


def _make_version(version_number: int, plan_data: dict, change_source="generated", id_=None):
    v = MagicMock()
    v.id = id_ or version_number
    v.version_number = version_number
    v.plan_data = plan_data
    v.change_source = change_source
    return v


def test_snapshot_creates_new_version(db, make_plan):
    """Первый snapshot → версия с version_number=1."""
    plan = make_plan(plan_data={"week_number": 1, "days": []})

    db.query.return_value.filter.return_value.scalar.return_value = None   # max(version_number) = None
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

    version = pvs.snapshot(
        plan=plan,
        changed_by_user_id=1,
        change_source="generated",
        db=db,
    )

    assert version.version_number == 1
    db.add.assert_called_once()
    db.flush.assert_called_once()


def test_snapshot_skips_unchanged(db, make_plan):
    """Если plan_data и change_source совпадают с последней версией — новая не создаётся."""
    plan_data = {"week_number": 1, "days": []}
    plan = make_plan(plan_data=plan_data)
    last_version = _make_version(1, plan_data, change_source="edited")

    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = last_version

    result = pvs.snapshot(
        plan=plan,
        changed_by_user_id=1,
        change_source="edited",
        db=db,
        skip_if_unchanged=True,
    )

    assert result is last_version
    db.add.assert_not_called()
    db.flush.assert_not_called()


def test_snapshot_force_creates_on_revert(db, make_plan):
    """Для revert skip_if_unchanged=False — версия создаётся даже при совпадении plan_data."""
    plan_data = {"week_number": 1, "days": []}
    plan = make_plan(plan_data=plan_data)
    last_version = _make_version(1, plan_data, change_source="edited")

    # max(version_number) = 1 → новая = 2
    db.query.return_value.filter.return_value.scalar.return_value = 1
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = last_version

    version = pvs.snapshot(
        plan=plan,
        changed_by_user_id=1,
        change_source="reverted",
        db=db,
        skip_if_unchanged=False,
    )

    assert version.version_number == 2
    db.add.assert_called_once()


def test_revert_to_approved_raises(db, make_plan):
    """Approved-план нельзя откатить — ТЗ 3.4."""
    plan = make_plan(status="approved")

    db.query.return_value.filter.return_value.first.return_value = plan

    with pytest.raises(ValueError, match="Утверждённый план нельзя откатить"):
        pvs.revert_to(plan_id=1, version_id=1, trainer_id=1, db=db)


def test_revert_to_missing_version_raises(db, make_plan):
    """Версия не найдена → LookupError."""
    plan = make_plan(status="edited")

    db.query.return_value.filter.return_value.first.side_effect = [
        plan,       # WeeklyPlan найден
        None,       # PlanVersion не найден
    ]

    with pytest.raises(LookupError, match="не найдена"):
        pvs.revert_to(plan_id=1, version_id=99, trainer_id=1, db=db)


def test_revert_to_same_state_raises(db, make_plan):
    """Откат к версии, идентичной текущей, — ValueError (нечего откатывать)."""
    plan_data = {"week_number": 1, "days": []}
    plan = make_plan(plan_data=plan_data, status="edited")
    target = _make_version(1, plan_data, id_=10)

    db.query.return_value.filter.return_value.first.side_effect = [plan, target]

    with pytest.raises(ValueError, match="уже совпадает"):
        pvs.revert_to(plan_id=1, version_id=10, trainer_id=1, db=db)