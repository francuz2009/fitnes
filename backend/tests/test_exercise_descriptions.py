from app.services.exercise_descriptions_v1 import enrich_description, technique_for


def test_recognized_exercises_have_distinct_guidance():
    assert technique_for("Жим ногами") != technique_for("Жим штанги лёжа")
    assert "таз" in technique_for("Румынская тяга")
    assert "колен" in technique_for("Bulgarian split squat")


def test_preserves_description_and_is_idempotent():
    original = "Описание тренера."
    updated = enrich_description(original, "Приседания")
    assert updated.startswith(original)
    assert enrich_description(updated, "Приседания") == updated


def test_unknown_exercise_is_unchanged():
    assert enrich_description(None, "Авторское упражнение") is None
    assert technique_for("Жим гантелей сидя") is None
    assert technique_for("Upright row") is None
    assert technique_for("Jump squat") is None


def test_uses_original_name_when_translation_is_unrecognized():
    assert "перекладин" in enrich_description(None, "Подтягивания с помощью", "Pull Up")


def test_english_description_is_preserved_after_russian_guidance():
    updated = enrich_description("Original instructions.", "Приседания")
    assert updated.startswith("Техника выполнения")
    assert updated.endswith("Original instructions.")
