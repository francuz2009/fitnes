from app.services.slot_planner import plan_week
from app.services.split_templates import resolve_scheme


def test_default_splits_separate_muscle_groups():
    expected = {
        2: ["upper_a", "lower_a"],
        3: ["push", "pull", "legs"],
        4: ["upper_a", "lower_a", "upper_b", "lower_b"],
        5: ["push", "pull", "legs", "upper_a", "lower_a"],
        6: ["push", "pull", "legs", "push", "pull", "legs"],
    }
    for sessions, keys in expected.items():
        assert [day.key for day in resolve_scheme(sessions).apply(sessions)] == keys


def test_planner_keeps_each_day_on_its_target_groups_with_small_catalog():
    groups = ("chest", "shoulders", "triceps", "back", "biceps", "legs", "glutes")
    pool = [
        {"id": index, "name": group, "muscle_groups": [group], "difficulty_level": "beginner"}
        for index, group in enumerate(groups, 1)
    ]
    days = resolve_scheme(6).apply(6)
    planned, _ = plan_week(days, pool, "beginner")
    for day, result in zip(days, planned):
        selected = {item["group"] for item in result["items"]}
        assert set(day.required_groups) <= selected
        assert selected <= set(day.required_groups) | set(day.optional_groups)
        ids = [item["exercise"]["id"] for item in result["items"]]
        assert len(ids) == len(set(ids))
