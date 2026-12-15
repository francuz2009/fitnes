"""
Rule Engine: 4 правила, кроме противопоказаний (там нужен db).
Противопоказания тестируются в e2e — они требуют Exercise в БД.
"""
from unittest.mock import MagicMock

from app.services import rule_engine as re_mod


def _draft_with_days(n_days: int, exercises_per_day: int = 1, variant_id: int = 1):
    d = MagicMock()
    d.days = [
        MagicMock(
            day_of_week=i + 1,
            exercises=[
                MagicMock(exercise_variant_id=variant_id, exercise_name="ex", intensity_note=None)
                for _ in range(exercises_per_day)
            ],
        )
        for i in range(n_days)
    ]
    return d


def _client(weekly_sessions=3, additional_sport_intensity=None, additional_sport_sessions=None,
            extracted_limitations=None):
    c = MagicMock()
    c.weekly_sessions = weekly_sessions
    c.additional_sport_intensity = additional_sport_intensity
    c.additional_sport_sessions = additional_sport_sessions
    c.extracted_limitations = extracted_limitations or []
    return c


def test_rule_day_count_mismatch(db):
    draft = _draft_with_days(n_days=2)
    client = _client(weekly_sessions=3)
    db.query.return_value.filter.return_value.all.return_value = []

    warnings = re_mod.run_rule_engine(draft, client, db)

    assert any("Несоответствие" in w for w in warnings)


def test_rule_duplicates_in_day(db):
    draft = _draft_with_days(n_days=1, exercises_per_day=2, variant_id=5)
    client = _client(weekly_sessions=1)
    db.query.return_value.filter.return_value.all.return_value = []

    warnings = re_mod.run_rule_engine(draft, client, db)

    assert any("дубли" in w.lower() for w in warnings)


def test_rule_overtraining_warning(db):
    """Высокий доп. спорт + >1 высокоинтенсивного дня → предупреждение."""
    draft = MagicMock()
    draft.days = [
        MagicMock(day_of_week=1, exercises=[MagicMock(exercise_variant_id=1, exercise_name="ex", intensity_note="высокая")]),
        MagicMock(day_of_week=2, exercises=[MagicMock(exercise_variant_id=2, exercise_name="ex", intensity_note="высокая")]),
    ]
    client = _client(weekly_sessions=2, additional_sport_intensity="high", additional_sport_sessions=3)
    db.query.return_value.filter.return_value.all.return_value = []

    warnings = re_mod.run_rule_engine(draft, client, db)

    assert any("перетренированности" in w for w in warnings)