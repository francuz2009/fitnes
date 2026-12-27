"""
Тесты группировки сплитов и правил объёма.

Покрывают:
  - справочник групп мышц и нормализацию сырых названий;
  - выбор схемы сплита по числу тренировок и уровень клиента;
  - подстановку объёма по уровню (новичок / средний / продвинутый);
  - подсчёт сетов на мышцу (1 за главную, 0.5 за вторую);
  - минимальный объём и предупреждения о недогруженных группах;
  - предупреждение «упражнение сложнее клиента».
"""
from app.services.split_templates import (
    MUSCLE_GROUP_LABELS,
    DayFocus,
    muscle_groups_from_exercise,
    parse_muscle_group,
    resolve_scheme,
    volume_for,
)

# ─── Группы мышц ─────────────────────────────────────────────────────────────


def test_parse_muscle_group_aliases():
    assert parse_muscle_group("lats") == "back"
    assert parse_muscle_group("middle back") == "back"
    assert parse_muscle_group("abdominals") == "abs"
    assert parse_muscle_group("trapezius") == "back"
    assert parse_muscle_group("quadriceps") == "legs"
    assert parse_muscle_group("pectorals") == "chest"
    assert parse_muscle_group("Спина") == "back"
    assert parse_muscle_group(None) is None
    assert parse_muscle_group("unknown-muscle") is None


def test_muscle_groups_keep_primary_order():
    groups = muscle_groups_from_exercise(["quadriceps", "glutes"], ["core", "quadriceps"])
    # quadriceps → legs (главная), glutes → glutes, core → abs; без дублей
    assert groups == ["legs", "glutes", "abs"]


def test_every_group_has_russian_label():
    for group in MUSCLE_GROUP_LABELS:
        assert MUSCLE_GROUP_LABELS[group]


# ─── Схемы сплитов ──────────────────────────────────────────────────────────


def test_resolve_scheme_by_sessions():
    assert resolve_scheme(2).code == "upper_lower_2"
    assert resolve_scheme(3).code == "ppl_3"
    assert resolve_scheme(4).code == "upper_lower_4"
    assert resolve_scheme(5).code == "ppl_upper_5"
    assert resolve_scheme(6).code == "ppl_6"


def test_resolve_scheme_level_does_not_jump_scheme():
    # Продвинутый с 3 тренировками не должен получать 6-дневный PPL.
    assert resolve_scheme(3, "advanced").code == "ppl_3"


def test_resolve_scheme_clamps_days():
    days = resolve_scheme(1).apply(2)
    assert len(days) == 2
    week = resolve_scheme(7).apply(7)
    assert len(week) == 7
    # подряд идущие дни не повторяют один и тот же ключ, если в схеме > 1 дня
    keys = [d.key for d in week]
    assert all(a != b for a, b in zip(keys, keys[1:]))


def test_resolve_scheme_explicit_choice():
    assert resolve_scheme(3, "beginner", preferred_code="ppl_3").code == "ppl_3"


def test_apply_substitutes_requested_number_of_days():
    scheme = resolve_scheme(4)  # верх/низ 4 дня
    days = scheme.apply(4)
    assert [d.label for d in days] == ["Верх A", "Низ A", "Верх B", "Низ B"]


def test_split_days_have_required_groups():
    for scheme in [resolve_scheme(n) for n in range(2, 7)]:
        for day in scheme.apply(scheme.days_per_week):
            assert day.required_groups, day.label
            assert day.slots, day.label
            for group in day.required_groups:
                assert group in MUSCLE_GROUP_LABELS, group


# ─── Объёмы ─────────────────────────────────────────────────────────────────


def test_volume_tweaks_by_level():
    beginner = volume_for("beginner", "main")
    intermediate = volume_for("intermediate", "main")
    advanced = volume_for("advanced", "main")
    # новичок — больше запаса (RIR 3), продвинутый — ближе к отказу (RIR 1)
    assert beginner.rir == 3
    assert intermediate.rir == 2
    assert advanced.rir == 1
    assert intermediate.sets == 3 and intermediate.rest_sec == 150


# ─── Проверки объёма (weight_updater) ───────────────────────────────────────


def _plan(*days):
    return {"days": list(days)}


def test_count_effective_sets_primary_and_secondary():
    from app.services.weight_updater import count_effective_sets

    plan = _plan(
        {
            "day_of_week": 1, "focus": "Всё тело A",
            "exercises": [{"exercise_variant_id": 1, "sets": 3},
                          {"exercise_variant_id": 2, "sets": 2}],
        },
        {"day_of_week": 3, "focus": "rest", "exercises": []},
    )
    groups = {1: ["legs", "glutes"], 2: ["chest", "triceps"]}
    totals = count_effective_sets(plan, groups)
    assert totals == {"legs": 3, "glutes": 1.5, "chest": 2, "triceps": 1}


def test_count_effective_sets_same_variant_in_many_days():
    from app.services.weight_updater import count_effective_sets

    plan = _plan(
        {"day_of_week": 1, "exercises": [{"exercise_variant_id": 5, "sets": 3}]},
        {"day_of_week": 3, "exercises": [{"exercise_variant_id": 5, "sets": 3}]},
    )
    assert count_effective_sets(plan, {5: ["legs"]}) == {"legs": 6}


def test_minimum_volume_warns_on_missing_back():
    from app.services.weight_updater import check_minimum_volume

    plan = _plan({
        "day_of_week": 1, "focus": "Ноги",
        "exercises": [{"exercise_variant_id": 1, "sets": 3}],
    })
    warnings = check_minimum_volume(plan, {1: ["legs", "glutes"]}, "intermediate")
    joined = " ".join(warnings)
    # 3 сета на ноги при норме 6 — тоже предупреждение (недогрузка)
    assert any(w.startswith("Мало объёма на ноги:") for w in warnings)
    assert "спина" in joined
    assert "грудь" in joined


def test_minimum_volume_low_muscle_group_by_group():
    from app.services.weight_updater import check_minimum_volume

    plan = _plan({
        "day_of_week": 1, "focus": "Ноги",
        "exercises": [{"exercise_variant_id": 1, "sets": 2}],
    })
    warnings = check_minimum_volume(plan, {1: ["legs"]}, "beginner")
    assert any("ноги" in w and "5" in w for w in warnings)  # 2 < 6-1


def test_level_conflicts_flags_too_advanced_exercise():
    from app.services.weight_updater import level_conflicts

    plan = _plan({
        "day_of_week": 2,
        "exercises": [{"exercise_variant_id": 3, "exercise_name": "Становая"}],
    })
    warnings = level_conflicts(plan, {3: "advanced"}, "beginner")
    assert warnings and "выше уровня клиента" in warnings[0]
    assert level_conflicts(plan, {3: "intermediate"}, "beginner") == []


# ─── Семантические дубли (rule_engine) ──────────────────────────────────────


class _Ex:
    def __init__(self, name, pattern, groups, primary=None):
        self.exercise_name = name
        self.movement_pattern = pattern
        self.primary_muscles = primary or []
        self.variant_context = {"muscle_groups": groups}


class _Planned:
    def __init__(self, vid, name):
        self.exercise_variant_id = vid
        self.exercise_name = name


def test_semantic_duplicates_same_muscle_and_pattern():
    from app.services.rule_engine import _check_semantic_duplicates

    ex_map = {
        1: _Ex("Тяга горизонтального блока", "horizontal_pull", ["back"]),
        2: _Ex("Тяга Т-грифа", "horizontal_pull", ["back"]),
        3: _Ex("Жим гантелей сидя", "vertical_push", ["shoulders"]),
        4: _Ex("Разводка гантелей", "fly", ["chest"]),
    }
    planned = [_Planned(1, "Тяга горизонтального блока"), _Planned(2, "Тяга Т-грифа"),
               _Planned(3, "Жим гантелей сидя"), _Planned(4, "Разводка гантелей")]
    warnings = _check_semantic_duplicates(planned, ex_map)
    assert len(warnings) == 1
    # Паттерн показывается семейством движения (тяги горизонтального блока).
    assert "back" in warnings[0] and "pull" in warnings[0]


def test_semantic_duplicates_no_false_positive_for_chest_day():
    """Модуль «1 жим + 1 разводка + 1 трицепс» не должен считаться дублем."""
    from app.services.rule_engine import _check_semantic_duplicates

    ex_map = {
        1: _Ex("Жим штанги лёжа", "horizontal_push", ["chest", "triceps"]),
        2: _Ex("Разводка гантелей", "fly", ["chest"]),
        3: _Ex("Разгибание рук на блоке", "extension", ["triceps"]),
    }
    planned = [_Planned(1, "Жим штанги лёжа"), _Planned(2, "Разводка гантелей"),
               _Planned(3, "Разгибание рук на блоке")]
    assert _check_semantic_duplicates(planned, ex_map) == []


# ─── Промпт со скелетом ─────────────────────────────────────────────────────


def test_build_plan_prompt_includes_split_skeleton():
    from app.services.agent.prompts import MAX_PROMPT_CHARS, build_plan_prompt

    scheme = resolve_scheme(3, preferred_code="full_body_3")
    days = scheme.apply(3)
    prompt = build_plan_prompt(
        {"fitness_level": "beginner", "extracted_limitations": []},
        [{"id": 117, "name": "Приседания со штангой", "movement_pattern": "squat",
          "muscle_groups": ["legs", "glutes"], "contraindications": []}],
        3, scheme=scheme, days=days,
    )
    assert "СКЕЛЕТ ТРЕНИРОВОЧНОГО СПЛИТА" in prompt
    assert "Всё тело A" in prompt and "Всё тело B" in prompt
    assert "Ноги" in prompt and "Грудь" in prompt
    # Профиль и инструкции идут до списка упражнений (проверка на :3b)
    assert prompt.index("ПРОФИЛЬ КЛИЕНТА") < prompt.index("ДОСТУПНЫЕ УПРАЖНЕНИЯ")
    assert len(prompt) <= MAX_PROMPT_CHARS


def test_prompt_budget_trims_pool_not_instructions():
    from app.services.agent import prompts

    big_pool = [
        {"id": i, "name": "Упражнение тестовое", "movement_pattern": "squat",
         "muscle_groups": ["legs"], "contraindications": []}
        for i in range(500)
    ]
    scheme = resolve_scheme(3)
    prompt = prompts.build_plan_prompt(
        {"fitness_level": "intermediate"}, big_pool, 3,
        scheme=scheme, days=scheme.apply(3),
    )
    assert len(prompt) <= prompts.MAX_PROMPT_CHARS
    # инструкции сохранились, пул обрезан до бюджетного размера
    assert "СКЕЛЕТ ТРЕНИРОВОЧНОГО СПЛИТА" in prompt
    assert "ДОСТУПНЫЕ УПРАЖНЕНИЯ" in prompt


def test_day_focus_dataclass_shape():
    day = DayFocus(key="push", label="Жим", required_groups=("chest",))
    assert day.key == "push" and day.required_groups == ("chest",)
    assert day.slots == () and day.optional_groups == ()
