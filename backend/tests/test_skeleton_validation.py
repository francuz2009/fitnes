from types import SimpleNamespace

from app.services.rule_engine import _check_against_skeleton
from app.services.split_templates import resolve_scheme


def test_three_day_split_is_validated_against_selected_groups():
    skeleton = resolve_scheme(3).apply(3)
    exercises = {}
    days = []
    for day_index, focus in enumerate(skeleton):
        selected = []
        for group in focus.required_groups:
            exercise_id = len(exercises) + 1
            exercises[exercise_id] = SimpleNamespace(primary_muscles=[group], variant_context={})
            selected.append(SimpleNamespace(exercise_variant_id=exercise_id))
        days.append(SimpleNamespace(day_of_week=day_index * 2 + 1, exercises=selected))
    assert _check_against_skeleton(SimpleNamespace(days=days), skeleton, exercises) == []
