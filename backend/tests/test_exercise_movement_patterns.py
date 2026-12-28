from app.services.exercise_movement_patterns_v1 import can_backfill, infer_pattern


def test_patterns_use_specific_movements():
    assert infer_pattern("Жим штанги лёжа") == "horizontal_push"
    assert infer_pattern("Жим ногами на икры") == "calf_raise"
    assert infer_pattern("Тяга", "Lat Pulldown") == "vertical_pull"
    assert infer_pattern("Румынская тяга") == "hinge"
    assert infer_pattern("Болгарский присед") == "lunge"


def test_ambiguous_names_are_not_inferred():
    assert infer_pattern("Жим сидя") is None
    assert infer_pattern("Приседания", "Jump Squat") is None
    assert infer_pattern("Тяга", "Upright Row") is None


def test_backfill_preserves_manual_and_detailed_patterns():
    assert can_backfill("compound", "free-exercise-db")
    assert not can_backfill("horizontal_push", "free-exercise-db")
    assert not can_backfill("push", "trainer")
