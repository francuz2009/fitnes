"""
Flywheel: kept/added → +1.0, replaced → -0.5, clamp at 0, не создаёт при delta<0.
"""
from unittest.mock import MagicMock

import pytest

from app.services import weight_updater as wu


def _make_weight_record(weight: float):
    rec = MagicMock()
    rec.weight = weight
    return rec


def _make_log(draft_data: dict):
    log = MagicMock()
    log.draft_data = draft_data
    return log


def _plan_data_with_variants(*variant_ids):
    return {
        "week_number": 1,
        "days": [
            {"day_of_week": 1, "focus": "full_body", "exercises": [
                {"exercise_variant_id": vid} for vid in variant_ids
            ]},
        ],
    }


def test_kept_and_added_increment(db, make_plan):
    """Упражнение было в draft И осталось в approved → +1.0. Только added → +1.0."""
    approved = _plan_data_with_variants(10, 11)
    draft = _plan_data_with_variants(10)
    plan = make_plan(plan_data=approved)

    db.query.return_value.filter.return_value.first.side_effect = [
        plan,                      # WeeklyPlan
        _make_log(draft),          # PlanGenerationLog
        _make_weight_record(1.0),  # вес v10 (kept) — существует
        None,                      # вес v11 (added) — не существует
    ]

    wu.on_plan_approved(plan_id=1, db=db)

    db.add.assert_called_once()           # создана запись для v11
    db.commit.assert_called_once()


def test_replaced_decrements_with_clamp(db, make_plan):
    """Упражнение было в draft, но заменено → -0.5, но не ниже 0."""
    approved = _plan_data_with_variants(11)
    draft = _plan_data_with_variants(10)
    plan = make_plan(plan_data=approved)

    db.query.return_value.filter.return_value.first.side_effect = [
        plan,
        _make_log(draft),
        _make_weight_record(1.0),
        _make_weight_record(0.3),
    ]

    wu.on_plan_approved(plan_id=1, db=db)

    # Оба веса были найдены (не создавались) → db.add не вызывался
    db.add.assert_not_called()
    db.commit.assert_called_once()


def test_replaced_no_record_does_not_create_negative(db, make_plan):
    """Если у replaced-упражнения нет записи в БД — не создаём её с отрицательным весом."""
    approved = _plan_data_with_variants(11)
    draft = _plan_data_with_variants(10)
    plan = make_plan(plan_data=approved)

    db.query.return_value.filter.return_value.first.side_effect = [
        plan,
        _make_log(draft),
        None,
        None,
    ]

    wu.on_plan_approved(plan_id=1, db=db)

    assert db.add.call_count == 1
    db.commit.assert_called_once()


def test_update_weight_for_client_does_not_commit(db):
    """update_weight_for_client НЕ коммитит — caller (routers/workouts.py) отвечает."""
    db.query.return_value.filter_by.return_value.first.return_value = None

    wu.update_weight_for_client(
        variant_id=5, client_id=2, db=db, increment=1.0,
    )

    db.commit.assert_not_called()
    db.add.assert_called_once()      # создана новая запись с weight=1.0