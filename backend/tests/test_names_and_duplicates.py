"""Тесты нормализации названий и сущностных дублей."""
from app.services.name_normalizer import normalize_exercise_name, short_display_name
from app.services.similarity import canonical_key, pattern_category, same_role


# ─── Названия ───────────────────────────────────────────────────────────────


def test_molot_name_fixed():
    assert normalize_exercise_name("Попеременно сгибание молот")[0] == "Сгибание рук «молот»"


def test_arnold_name_fixed():
    assert normalize_exercise_name("Жим гантелей Арнольда")[0] == "Жим Арнольда"


def test_english_phrase_translated():
    assert normalize_exercise_name("Barbell Bench Press")[0] == "Жим штанги лёжа"
    assert normalize_exercise_name("Lat Pulldown")[0] == "Тяга верхнего блока"


def test_unknown_english_not_garbled():
    """Незнакомую английскую фразу не переводим кусками."""
    name, changed = normalize_exercise_name("Unrecognized Weird Exercise")
    assert name == "Unrecognized Weird Exercise"
    assert changed is False


def test_latin_bracket_removed():
    name, _ = normalize_exercise_name("Подтягивания с поддержкой бандажа (Pull Through)")
    assert "(" not in name


def test_short_display_name_adds_equipment():
    # инвентарь добавляется, только если его нет в названии; «приседания» в БД
    # нормализуется до «Приседания со штангой», поэтому берём нейтральное имя.
    assert short_display_name("Жим гантелей лёжа", ["dumbbell"]) == "Жим гантелей лёжа"
    assert short_display_name("Отжимания", ["barbell"]) == "Отжимания (штанга)"
    # инвентарь уже в названии — не дублируем
    assert short_display_name("Жим гантелей лёжа", ["dumbbell"]) == "Жим гантелей лёжа"
    # пустая подпись для unknown equipment
    assert short_display_name("Отжимания", ["other"]) == "Отжимания"


# ─── Канонические ключи ─────────────────────────────────────────────────────


def test_canonical_key_equates_equipment():
    assert canonical_key("Жим штанги лёжа") == canonical_key("Жим гантелей лёжа")


def test_canonical_key_distinguishes_movements():
    assert canonical_key("Жим штанги лёжа") != canonical_key("Разводка гантелей")
    assert canonical_key("Приседания со штангой") != canonical_key("Разводка гантелей")


def test_role_key_by_group_and_pattern():
    ex = {"name": "Жим лёжа", "muscle_groups": ["chest"], "movement_pattern": "horizontal_push"}
    assert same_role(
        ex,
        {"name": "Жим лёжа", "muscle_groups": ["chest"], "movement_pattern": "horizontal_push"},
    )
    assert not same_role(
        ex,
        {"name": "Подтягивания", "muscle_groups": ["back"], "movement_pattern": "vertical_pull"},
    )


def test_pattern_category_groups_pushes_together():
    assert pattern_category("horizontal_push") == pattern_category("vertical_push") == "push"
    assert pattern_category("horizontal_pull") == pattern_category("vertical_pull") == "pull"


# ─── Планер: нет дублей ролей в плане ──────────────────────────────────────


def test_planner_avoids_role_duplicates():
    from app.services.slot_planner import plan_week
    from app.services.split_templates import resolve_scheme

    pool = [
        {"id": 1, "name": "Жим штанги лёжа", "muscle_groups": ["chest", "triceps"],
         "movement_pattern": "horizontal_push", "difficulty_level": "intermediate",
         "equipment": ["barbell"], "source": "free-exercise-db"},
        {"id": 2, "name": "Жим гантелей лёжа", "muscle_groups": ["chest", "triceps"],
         "movement_pattern": "horizontal_push", "difficulty_level": "intermediate",
         "equipment": ["dumbbell"], "source": "ai_generated"},
        {"id": 3, "name": "Разводка гантелей", "muscle_groups": ["chest"],
         "movement_pattern": "fly", "difficulty_level": "intermediate",
         "equipment": ["dumbbell"], "source": "free-exercise-db"},
        {"id": 4, "name": "Приседания со штангой", "muscle_groups": ["legs", "glutes"],
         "movement_pattern": "squat", "difficulty_level": "intermediate",
         "equipment": ["barbell"], "source": "free-exercise-db"},
    ]
    days = resolve_scheme(3).apply(3)
    planned, _ = plan_week(days, pool, client_level="intermediate", seed=1)
    ids = [item["exercise"]["id"] for day in planned for item in day["items"]]
    # В одном дне жим и жим гантелей запрещены: одна роль.
    # (Между днями повтор допустим, если у пула нет других вариантов.)
    for day in planned:
        day_ids = [item["exercise"]["id"] for item in day["items"]]
        assert not (1 in day_ids and 2 in day_ids), day_ids


def test_planner_prefers_verified_source():
    from app.services.slot_planner import plan_week
    from app.services.split_templates import resolve_scheme

    pool = [
        {"id": 10, "name": "Жим гантелей лёжа", "muscle_groups": ["chest"],
         "movement_pattern": "horizontal_push", "difficulty_level": "intermediate",
         "equipment": ["dumbbell"], "source": "ai_generated"},
        {"id": 11, "name": "Жим штанги лёжа", "muscle_groups": ["chest"],
         "movement_pattern": "horizontal_push", "difficulty_level": "intermediate",
         "equipment": ["barbell"], "source": "free-exercise-db"},
    ]
    days = resolve_scheme(2).apply(2)
    planned, _ = plan_week(days, pool, client_level="intermediate", seed=1)
    chosen = [item["exercise"]["id"] for day in planned for item in day["items"] if
              item["exercise"]["id"] in (10, 11)]
    assert chosen and chosen[0] == 11
