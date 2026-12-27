from types import SimpleNamespace
from unittest.mock import MagicMock

from app.routers.workouts import WorkoutLogRequest, log_client_workout


def test_repeated_log_returns_existing_session():
    plan = SimpleNamespace(
        id=4, client_id=3,
        plan_data={
            "days": [{"exercises": [{"exercise_variant_id": 8}]}],
            "completed_days": {"0": {"session_id": "existing", "exercise_count": 1}},
        },
    )
    db = MagicMock()
    db.query.return_value.filter.return_value.with_for_update.return_value.first.return_value = plan
    result = log_client_workout(
        WorkoutLogRequest(plan_id=4, day_index=0, entries=[{"exercise_variant_id": 8}]),
        SimpleNamespace(id=3, role="client"),
        db,
    )
    assert result["session_id"] == "existing"
    db.add.assert_not_called()
    db.commit.assert_not_called()
