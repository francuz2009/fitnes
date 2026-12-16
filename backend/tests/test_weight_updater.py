"""
Flywheel: kept/added → +1.0, replaced → -0.5, clamp at 0, не создаёт при delta<0.

Вес теперь читается ОДНИМ запросом (IN над variant_id), поэтому мок сессии
задаёт три цепочки явно: plan, generation log и строки весов.
"""
from unittest.mock import MagicMock

from app.services import weight_updater as wu


class _WeightRow:
    """Минимальная замена ORM-строке ExerciseVariantWeight (без MagicMock)."""

    def __init__(self, variant_id: int, weight: float):
        self.variant_id = variant_id
        self.weight = weight


def _make_log(draft_data: dict):
    log = MagicMock()
    log.draft_data = draft_data
    return log


def _mock_session(plan, log, rows):
    """
    Session, у которой:
      query(...).filter(...).first()    -> plan (WeeklyPlan)
      query(...).filter_by(...).first() -> log  (PlanGenerationLog)
      query(...).filter(...).all()      -> rows (ExerciseVariantWeight)
    """
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = plan
    db.query.return_value.filter_by.return_value.first.return_value = log
    db.query.return_value.filter.return_value.all.return_value = rows
    return db


def _plan_data_with_variants(*variant_ids):
    return {
        "week_number": 1,
        "days": [
            {"day_of_week": 1, "focus": "full_body", "exercises": [
                {"exercise_variant_id": vid} for vid in variant_ids
            ]},
        ],
    }


def test_kept_and_added_increment(make_plan):
    """Было в draft И осталось в approved → +1.0; только added → +1.0."""
    plan = make_plan(plan_data=_plan_data_with_variants(10, 11))
    plan.client_id = 7
    existing_weight = _WeightRow(variant_id=10, weight=1.0)   # kept
    db = _mock_session(plan, _make_log(_plan_data_with_variants(10)), [existing_weight])

    wu.on_plan_approved(plan_id=1, db=db)

    db.add.assert_called_once()            # nueva запись только для v11 (added)
    db.commit.assert_called_once()
    assert existing_weight.weight == 2.0   # kept: 1.0 + 1.0


def test_replaced_decrements_with_clamp(make_plan):
    """Упражнение было в draft, но заменено → -0.5, но не ниже 0."""
    plan = make_plan(plan_data=_plan_data_with_variants(11))
    plan.client_id = 7
    added_weight = _WeightRow(variant_id=11, weight=1.0)      # added by trainer
    replaced_weight = _WeightRow(variant_id=10, weight=0.3)   # заменено
    db = _mock_session(
        plan, _make_log(_plan_data_with_variants(10)),
        [added_weight, replaced_weight],
    )

    wu.on_plan_approved(plan_id=1, db=db)

    db.add.assert_not_called()             # оба веса существовали
    db.commit.assert_called_once()
    assert added_weight.weight == 2.0      # +1.0
    assert replaced_weight.weight == 0.0   # 0.3 - 0.5 → clamp в 0


def test_replaced_no_record_does_not_create_negative(make_plan):
    """Нет записи для replaced-упражнения — не создаём её с отрицательным весом."""
    plan = make_plan(plan_data=_plan_data_with_variants(11))
    db = _mock_session(plan, _make_log(_plan_data_with_variants(10)), [])

    wu.on_plan_approved(plan_id=1, db=db)

    # Создаётся только положительная запись (added v11), для v10 — нет.
    assert db.add.call_count == 1
    db.commit.assert_called_once()


def test_update_weight_for_client_does_not_commit(db):
    """update_weight_for_client НЕ коммитит — caller (routers/workouts.py) отвечает."""
    db.query.return_value.filter_by.return_value.first.return_value = None

    wu.update_weight_for_client(variant_id=5, client_id=2, db=db, increment=1.0)

    db.commit.assert_not_called()
    db.add.assert_called_once()            # создана новая запись с weight=1.0
