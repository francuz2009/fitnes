from app.services.split_templates import volume_for, volume_for_profile


def test_goal_changes_repetitions():
    assert volume_for_profile("intermediate", "main", "strength").reps == "6-8"
    assert volume_for_profile("intermediate", "main", "endurance").reps == "12-15"
    assert volume_for_profile("intermediate", "main", None) == volume_for("intermediate", "main")


def test_high_sport_load_reduces_initial_volume():
    base = volume_for_profile("intermediate", "main", "health")
    adjusted = volume_for_profile("intermediate", "main", "health", "high", 3)
    assert adjusted.sets < base.sets
    assert adjusted.rir >= 3
