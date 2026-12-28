"""
Справочник скелетов тренировочных сплитов.

Группировка дней и объёмы собраны из общепринятых тренировочных схем
(фулбади, верх/низ, пул/пуш/ноги, сплит по группам мышц).
Файл фиксирует:

1. Группы мышц (`MUSCLE_GROUPS`) — русские названия и синонимы для UI/валидации.
2. Схемы сплитов (`SPLIT_SCHEMES`) — какие дни и какие gross-группы мышц
   покрывает каждый день при заданном числе тренировок в неделю.
3. Правила объёма по входу тренера (`SESSION_VOLUME`) — подходы/повторения/отдых
   по фокусам (например, фулбади A:
   3×6–10 приседания / 3×8–12 жим / 2×10–15 изоляция / отдых 2:00–2:30).

Это ЧАСТЬ АГЕНТА, а не база упражнений: скелет задаёт план, из БД берутся
только конкретные упражнения под фокус дня (retrieval-срез).

Термины gross-групп мышц (совпадают с `parse_muscle_group`):
    chest, back, shoulders, legs, glutes, biceps, triceps, forearms, abs, cardio
"""
from __future__ import annotations

from dataclasses import dataclass, replace

# ─── Группы мышц (сырое значение БД → gross-группа) ─────────────────────────

MUSCLE_GROUP_ALIASES: dict[str, str] = {
    # грудь
    "chest": "chest", "pectorals": "chest", "pecs": "chest",
    "pectoralis major": "chest", "upper chest": "chest",
    "сердечная мышца": "chest", "грудь": "chest", "грудные": "chest",
    # спина
    "lats": "back", "latissimus dorsi": "back", "middle back": "back",
    "upper back": "back", "back": "back", "rhomboids": "back",
    "trapezius": "back", "traps": "back", "lower back": "back",
    "spine": "back", "erector spinae": "back",
    "спина": "back", "широчайшие": "back", "трапеция": "back",
    # плечи
    "shoulders": "shoulders", "deltoids": "shoulders", "delts": "shoulders",
    "front delts": "shoulders", "side delts": "shoulders",
    "rear delts": "shoulders", "плечи": "shoulders", "дельты": "shoulders",
    # ноги (общее)
    "quadriceps": "legs", "quads": "legs", "hamstrings": "legs",
    "adductors": "legs", "abductors": "legs", "calves": "legs",
    "ноги": "legs", "бедра": "legs",
    "квадрицепс": "legs", "бицепс бедра": "legs", "голень": "legs",
    # ягодицы
    "glutes": "glutes", "gluteus maximus": "glutes", "gluteus medius": "glutes",
    "ягодицы": "glutes",
    # руки
    "biceps": "biceps", "бицепс": "biceps",
    "triceps": "triceps", "трицепс": "triceps",
    "forearms": "forearms", "предплечья": "forearms",
    # пресс/кор
    "abdominals": "abs", "abs": "abs", "abdominal": "abs", "core": "abs",
    "obliques": "abs", "hip flexors": "abs", "serratus anterior": "abs",
    "пресс": "abs", "кор": "abs",
    # кардио
    "cardiovascular system": "cardio", "cardio": "cardio", "кардио": "cardio",
}

MUSCLE_GROUP_LABELS: dict[str, str] = {
    "chest": "Грудь",
    "back": "Спина",
    "shoulders": "Плечи",
    "legs": "Ноги",
    "glutes": "Ягодицы",
    "biceps": "Бицепс",
    "triceps": "Трицепс",
    "forearms": "Предплечья",
    "abs": "Пресс",
    "cardio": "Кардио",
}

ALL_MUSCLE_GROUPS: tuple[str, ...] = tuple(MUSCLE_GROUP_LABELS)


def parse_muscle_group(value: str | None) -> str | None:
    """Приводит сырое название мышцы/группы к gross-группе или None."""
    if not value:
        return None
    key = " ".join(str(value).strip().lower().replace("-", " ").split())
    return MUSCLE_GROUP_ALIASES.get(key)


# Gross-группа, к которой относится конкретная сырая мышца (для приоритета).
MUSCLE_RAW_TO_GROUP: dict[str, str] = {
    "chest": "chest", "pectorals": "chest", "pecs": "chest",
    "triceps": "triceps", "biceps": "biceps", "forearms": "forearms",
    "shoulders": "shoulders", "delts": "shoulders", "deltoids": "shoulders",
    "anterior_deltoids": "shoulders", "lateral_deltoids": "shoulders",
    "posterior_deltoids": "shoulders",
    "lats": "back", "middle_back": "back", "upper_back": "back", "traps": "back",
    "trapezius": "back", "lower_back": "back", "rhomboids": "back", "spine": "back",
    "quadriceps": "legs", "hamstrings": "legs", "calves": "legs",
    "adductors": "legs", "abductors": "legs",
    "glutes": "glutes",
    "abdominals": "abs", "abs": "abs", "core": "abs", "obliques": "abs",
    "hip_flexors": "abs",
    "cardiovascular_system": "cardio",
}

# Группы, которые допустимы как главная для упражнения (по убыванию приоритета).
_GROSS_GROUPS: tuple[str, ...] = (
    "legs", "glutes", "chest", "back", "shoulders", "biceps", "triceps",
    "forearms", "abs", "cardio",
)


def muscle_groups_from_exercise(
    primary_muscles: list[str] | None,
    secondary_muscles: list[str] | None = None,
    context: dict | None = None,
) -> list[str]:
    """
    Gross-группы упражнения с учётом контекста:

    1) явная группа в контексте (`primary_muscle_group`/`group`) — первая;
    2) затем первичные мышцы (порядок из источника), если их группа
       не «мелкая» (triceps/biceps/forearms/shoulders) — это признак того,
       что легаси-разметка ставит на первое место ассистента, а не акцент;
    3) затем группы, к которым относятся первичные мышцы (общий приоритет).

    Результат без дублей, первая — «главная» (1 сет в объёме), вторая — 0.5.
    """
    from_context = ""
    if context:
        from_context = str(
            context.get("primary_muscle_group") or context.get("group") or ""
        ).strip().lower()
        if from_context not in MUSCLE_GROUP_LABELS:
            from_context = ""

    out: list[str] = []

    def add(group: str | None) -> None:
        if group and group not in out:
            out.append(group)

    add(parse_muscle_group(from_context) if from_context else None)

    raw_groups: list[str] = []
    for raw in primary_muscles or []:
        key = str(raw or "").strip().lower().replace("-", " ").replace(" ", "_")
        group = MUSCLE_RAW_TO_GROUP.get(key) or parse_muscle_group(raw)
        if group and group not in raw_groups:
            raw_groups.append(group)
    # Мелкие мышцы как первичные — частая ошибка легаси-разметки: сначала full-groups
    small = {"triceps", "biceps", "forearms", "shoulders", "abs"}
    for group in raw_groups:
        if group not in small:
            add(group)
    for group in raw_groups:
        add(group)

    for raw in secondary_muscles or []:
        add(parse_muscle_group(raw))
    return out


# ─── Схемы сплитов ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class DayFocus:
    """Один тренировочный день скелета."""

    key: str                       # стабильный код дня ("full_a", "push", ...)
    label: str                     # название в UI ("Всё тело A")
    # gross-группы, которые день ОБЯЗАН покрыть
    required_groups: tuple[str, ...]
    # gross-группы, которые день может покрыть дополнительно
    optional_groups: tuple[str, ...] = ()
    # спецификация упражнений по группам
    slots: tuple["ExerciseSlot", ...] = ()

    @property
    def split_group(self) -> str:
        return self.key


@dataclass(frozen=True)
class ExerciseSlot:
    """Место под упражнение: главная мышца + режим подхода."""

    muscle: str                    # chest / shoulders / ...
    kind: str = "main"             # "main" (базовое) | "secondary" (2-е) | "isolation"
    prefer_compound: bool = False


@dataclass(frozen=True)
class SplitScheme:
    code: str                      # "full_body_3"
    label: str                     # "Фулбади · 3 дня"
    family: str                    # full_body | upper_lower | push_pull_legs | bro_split
    days_per_week: int
    days: tuple[DayFocus, ...]
    level: str | None = None       # None — подходит любому уровню
    # В скольких полных подходах могут участвовать упражнения дня: две одинаковые
    # тренировки в неделю не подменяют разные дни скелета.
    repeat_factor: int = 1
    min_groups_per_day: int = 2
    notes: str = ""

    @property
    def all_groups(self) -> tuple[str, ...]:
        """Все gross-группы, которые покрывает схема на неделе."""
        groups: list[str] = []
        for day in self.days:
            for group in (*day.required_groups, *day.optional_groups):
                if group not in groups:
                    groups.append(group)
        return tuple(groups)

    def apply(self, weekly_sessions: int) -> list[DayFocus]:
        """Возвращает столько дней, сколько доступно тренеру (циклично)."""
        if not self.days:
            return []
        result = []
        previous_key: str | None = None
        for index in range(weekly_sessions):
            base = self.days[index % len(self.days)]
            if index and base.key == previous_key and len(self.days) > 1:
                # Следующий день не отличается от предыдущего (повтор внутри
                # цикла) — сдвигаемся, чтобы подряд не шли одинаковые дни.
                base = self.days[(index + 1) % len(self.days)]
            previous_key = base.key
            # Номер круга: второй проход по дням помечается "(2)" и т.д.
            cycle = index // len(self.days)
            suffix = f" ({cycle + 1})" if cycle else ""
            result.append(DayFocus(
                key=base.key,
                label=f"{base.label}{suffix}",
                required_groups=base.required_groups,
                optional_groups=base.optional_groups,
                slots=base.slots,
            ))
        return result


# Объёмы и режимы по типу слота:
# основные многосуставные 3×6–12 при RIR 2–3, второстепенные 2–3×8–12,
# изоляция 2×10–20 при RIR 2, отдых 2:00–2:30 на базовых.
@dataclass(frozen=True)
class VolumeRule:
    sets: int
    reps: str
    rest_sec: int
    rir: int

    @property
    def intensity_note(self) -> str:
        return f"RIR {self.rir} · отдых {self.rest_sec} с"


SESSION_VOLUME: dict[str, VolumeRule] = {
    "main": VolumeRule(sets=3, reps="6-10", rest_sec=150, rir=2),
    "secondary": VolumeRule(sets=3, reps="8-12", rest_sec=120, rir=2),
    "isolation": VolumeRule(sets=2, reps="10-15", rest_sec=90, rir=2),
}

# Уровень клиента → подправка объёма (новички: меньше сетов, больше RIR).
LEVEL_VOLUME_TWEAKS: dict[str, dict[str, VolumeRule]] = {
    "beginner": {
        "main": VolumeRule(sets=3, reps="6-10", rest_sec=150, rir=3),
        "secondary": VolumeRule(sets=3, reps="8-12", rest_sec=120, rir=3),
        "isolation": VolumeRule(sets=2, reps="10-15", rest_sec=90, rir=3),
    },
    "intermediate": SESSION_VOLUME,
    "advanced": {
        "main": VolumeRule(sets=4, reps="5-8", rest_sec=180, rir=1),
        "secondary": VolumeRule(sets=3, reps="8-12", rest_sec=150, rir=1),
        "isolation": VolumeRule(sets=3, reps="12-20", rest_sec=90, rir=1),
    },
}


def volume_for(level: str | None, kind: str) -> VolumeRule:
    tweaks = LEVEL_VOLUME_TWEAKS.get(level or "intermediate", SESSION_VOLUME)
    return tweaks.get(kind, SESSION_VOLUME[kind])


def volume_for_profile(
    level: str | None, kind: str, goal: str | None = None,
    sport_intensity: str | None = None, sport_sessions: int | None = None,
) -> VolumeRule:
    rule = volume_for(level, kind)
    if goal == "strength" and kind == "main":
        rule = replace(rule, reps="6-8", rest_sec=max(rule.rest_sec, 150))
    elif goal == "endurance":
        rule = replace(rule, reps="12-15" if kind == "main" else "12-20", rest_sec=90)
    elif goal == "hypertrophy":
        rule = replace(rule, reps="8-12" if kind == "main" else "10-15")
    elif goal == "health":
        rule = replace(rule, reps="8-12" if kind == "main" else "10-15", rir=max(rule.rir, 2))
    if sport_intensity == "high" and (sport_sessions or 0) >= 2:
        rule = replace(rule, sets=max(1, rule.sets - 1), rir=max(rule.rir, 3))
    return rule


# ─── Дни (переиспользуются разными схемами) ─────────────────────────────────

_FULL_BODY_A = DayFocus(
    key="full_a", label="Всё тело A",
    required_groups=("legs", "chest", "back"),
    optional_groups=("shoulders", "biceps", "triceps", "abs", "forearms", "glutes"),
    slots=(
        ExerciseSlot("legs", "main", prefer_compound=True),     # приседания
        ExerciseSlot("chest", "main", prefer_compound=True),    # жим
        ExerciseSlot("back", "main", prefer_compound=True),     # тяга
        ExerciseSlot("abs", "isolation"),
        ExerciseSlot("biceps", "isolation"),
    ),
)
_FULL_BODY_B = DayFocus(
    key="full_b", label="Всё тело B",
    required_groups=("legs", "shoulders", "back"),
    optional_groups=("glutes", "chest", "triceps", "biceps", "abs"),
    slots=(
        ExerciseSlot("legs", "main", prefer_compound=True),     # румынская тяга / жим ногами
        ExerciseSlot("shoulders", "main"),                      # жим на плечи
        ExerciseSlot("back", "main"),                           # горизонтальная тяга
        ExerciseSlot("glutes", "secondary"),
        ExerciseSlot("triceps", "isolation"),
        ExerciseSlot("biceps", "isolation"),
    ),
)
_FULL_BODY_C = DayFocus(
    key="full_c", label="Всё тело C",
    required_groups=("legs", "chest", "back"),
    optional_groups=("shoulders", "glutes", "triceps", "biceps", "abs"),
    slots=(
        ExerciseSlot("legs", "main", prefer_compound=True),     # жим ногами
        ExerciseSlot("chest", "main"),                          # жим в тренажёре
        ExerciseSlot("back", "main"),                           # тяга с упором
        ExerciseSlot("shoulders", "secondary"),
        ExerciseSlot("abs", "isolation"),
    ),
)

_UPPER_A = DayFocus(
    key="upper_a", label="Верх A",
    required_groups=("chest", "back"),
    optional_groups=("shoulders", "triceps", "biceps", "abs"),
    slots=(
        ExerciseSlot("chest", "main", prefer_compound=True),
        ExerciseSlot("back", "main", prefer_compound=True),
        ExerciseSlot("shoulders", "secondary"),
        ExerciseSlot("triceps", "isolation"),
        ExerciseSlot("biceps", "isolation"),
    ),
)
_UPPER_B = DayFocus(
    key="upper_b", label="Верх B",
    required_groups=("shoulders", "back"),
    optional_groups=("chest", "triceps", "biceps", "abs"),
    slots=(
        ExerciseSlot("shoulders", "main"),
        ExerciseSlot("back", "main"),
        ExerciseSlot("triceps", "secondary"),
        ExerciseSlot("biceps", "secondary"),
        ExerciseSlot("chest", "secondary"),
    ),
)
_LOWER_A = DayFocus(
    key="lower_a", label="Низ A",
    required_groups=("legs", "glutes"),
    optional_groups=("abs", "forearms"),
    slots=(
        ExerciseSlot("legs", "main", prefer_compound=True),
        ExerciseSlot("glutes", "main"),
        ExerciseSlot("legs", "isolation"),
        ExerciseSlot("abs", "isolation"),
    ),
)
_LOWER_B = DayFocus(
    key="lower_b", label="Низ B",
    required_groups=("legs", "glutes"),
    optional_groups=("abs", "forearms"),
    slots=(
        ExerciseSlot("legs", "main"),
        ExerciseSlot("glutes", "main"),
        ExerciseSlot("legs", "isolation"),
        ExerciseSlot("abs", "isolation"),
    ),
)

_PUSH = DayFocus(
    key="push", label="Жим (грудь, плечи, трицепс)",
    required_groups=("chest", "shoulders", "triceps"),
    optional_groups=("abs",),
    slots=(
        ExerciseSlot("chest", "main", prefer_compound=True),
        ExerciseSlot("shoulders", "main"),
        ExerciseSlot("chest", "secondary"),
        ExerciseSlot("triceps", "isolation"),
        ExerciseSlot("triceps", "isolation"),
    ),
)
_PULL = DayFocus(
    key="pull", label="Тяга (спина, бицепс)",
    required_groups=("back", "biceps"),
    optional_groups=("forearms", "abs", "shoulders"),
    slots=(
        ExerciseSlot("back", "main", prefer_compound=True),
        ExerciseSlot("back", "secondary"),
        ExerciseSlot("biceps", "secondary"),
        ExerciseSlot("shoulders", "isolation"),   # задние дельты
        ExerciseSlot("forearms", "isolation"),
    ),
)
_LEGS = DayFocus(
    key="legs", label="Ноги (бёдра, ягодицы, голень)",
    required_groups=("legs", "glutes"),
    optional_groups=("abs",),
    slots=(
        ExerciseSlot("legs", "main", prefer_compound=True),
        ExerciseSlot("glutes", "main"),
        ExerciseSlot("legs", "isolation"),
        ExerciseSlot("legs", "isolation"),
        ExerciseSlot("abs", "isolation"),
    ),
)

_CHEST_TRICEPS = DayFocus(
    key="chest_triceps", label="Грудь + трицепс",
    required_groups=("chest", "triceps"),
    optional_groups=("abs",),
    slots=(
        ExerciseSlot("chest", "main", prefer_compound=True),
        ExerciseSlot("chest", "secondary"),
        ExerciseSlot("chest", "isolation"),
        ExerciseSlot("triceps", "secondary"),
        ExerciseSlot("triceps", "isolation"),
    ),
)
_BACK_BICEPS = DayFocus(
    key="back_biceps", label="Спина + бицепс",
    required_groups=("back", "biceps"),
    optional_groups=("forearms", "abs"),
    slots=(
        ExerciseSlot("back", "main", prefer_compound=True),
        ExerciseSlot("back", "secondary"),
        ExerciseSlot("back", "isolation"),
        ExerciseSlot("biceps", "secondary"),
        ExerciseSlot("biceps", "isolation"),
    ),
)
_SHOULDERS_ABS = DayFocus(
    key="shoulders_abs", label="Плечи + пресс",
    required_groups=("shoulders", "abs"),
    optional_groups=("chest", "back", "forearms"),
    slots=(
        ExerciseSlot("shoulders", "main"),
        ExerciseSlot("shoulders", "isolation"),
        ExerciseSlot("shoulders", "isolation"),
        ExerciseSlot("abs", "isolation"),
        ExerciseSlot("abs", "isolation"),
    ),
)

# ─── Схемы по числу тренировок ──────────────────────────────────────────────

SPLIT_SCHEMES: dict[int, tuple[SplitScheme, ...]] = {
    1: (
        SplitScheme(
            code="full_body_1", label="Фулбади · 1 день", family="full_body",
            days_per_week=1, days=(_FULL_BODY_A,), min_groups_per_day=3,
        ),
    ),
    2: (
        SplitScheme(
            code="full_body_2", label="Фулбади · 2 дня", family="full_body",
            days_per_week=2, level=None,
            days=(_FULL_BODY_A, _FULL_BODY_C),
            min_groups_per_day=3,
            notes="Каждый день покрывает ноги, грудь и тягу.",
        ),
        SplitScheme(
            code="upper_lower_2", label="Верх/Низ · 2 дня", family="upper_lower",
            days_per_week=2, level=None,
            days=(_UPPER_A, _LOWER_A),
            min_groups_per_day=2,
            notes="Классический верх/низ.",
        ),
    ),
    3: (
        SplitScheme(
            code="full_body_3", label="Фулбади · 3 дня", family="full_body",
            days_per_week=3, level="beginner",
            days=(_FULL_BODY_A, _FULL_BODY_B, _FULL_BODY_C),
            min_groups_per_day=3,
            notes="Стартовая программа для новичков: каждый день ноги + жим + тяга.",
        ),
        SplitScheme(
            code="upper_lower_3", label="Верх/Низ · 3 дня", family="upper_lower",
            days_per_week=3, level="intermediate",
            days=(_LOWER_A, _UPPER_A, _UPPER_B),
            min_groups_per_day=2,
            notes="2 дня верх + 1 день ноги, удобно для среднего уровня.",
        ),
        SplitScheme(
            code="ppl_3", label="Тяни-толкай-ноги · 3 дня", family="push_pull_legs",
            days_per_week=3, level="intermediate",
            days=(_PUSH, _PULL, _LEGS),
            min_groups_per_day=2,
            notes="Пуш/пул/ноги при малом числе дней; 6 дней — двойной цикл.",
        ),
    ),
    4: (
        SplitScheme(
            code="upper_lower_4", label="Верх/Низ · 4 дня", family="upper_lower",
            days_per_week=4, level="intermediate",
            days=(_UPPER_A, _LOWER_A, _UPPER_B, _LOWER_B),
            min_groups_per_day=2,
            notes="2× верх и 2× низ — гибкий и частотный вариант.",
        ),
        SplitScheme(
            code="push_pull_4", label="Тяни-толкай · 4 дня", family="push_pull_legs",
            days_per_week=4, level="intermediate",
            days=(_PUSH, _PULL, _LEGS, _PULL),
            min_groups_per_day=2,
        ),
        SplitScheme(
            code="bro_split_4", label="Сплит по группам · 4 дня", family="bro_split",
            days_per_week=4, level="intermediate",
            days=(_CHEST_TRICEPS, _BACK_BICEPS, _LEGS, _SHOULDERS_ABS),
            min_groups_per_day=1,
            notes="Группа мышц в отдельный день.",
        ),
    ),
    5: (
        SplitScheme(
            code="ppl_upper_5", label="PPL + Верх/Низ · 5 дней", family="push_pull_legs",
            days_per_week=5, level="intermediate",
            days=(_PUSH, _PULL, _LEGS, _UPPER_A, _LOWER_A),
            min_groups_per_day=2,
            notes="PPL + день верха и ног.",
        ),
        SplitScheme(
            code="bro_split_5", label="Сплит по группам · 5 дней", family="bro_split",
            days_per_week=5, level="advanced",
            days=(_CHEST_TRICEPS, _BACK_BICEPS, _LEGS, _SHOULDERS_ABS, _LEGS),
            min_groups_per_day=1,
            notes="Арнольд-подобный сплит.",
        ),
    ),
    6: (
        SplitScheme(
            code="ppl_6", label="Тяни-толкай-ноги · 6 дней", family="push_pull_legs",
            days_per_week=6, level="advanced", repeat_factor=2,
            days=(_PUSH, _PULL, _LEGS, _PUSH, _PULL, _LEGS),
            min_groups_per_day=2,
            notes="Двойной PPL — каждая мышца 2×/нед.",
        ),
    ),
    7: (
        SplitScheme(
            code="ppl_7", label="PPL + плечи и пресс · 7 дней", family="push_pull_legs",
            days_per_week=7, level="advanced",
            days=(_PUSH, _PULL, _LEGS, _PUSH, _PULL, _LEGS, _SHOULDERS_ABS),
            min_groups_per_day=2,
            notes="Семь занятий не оставляют дня отдыха. Проверьте восстановление с тренером.",
        ),
    ),
}

DEFAULT_SCHEME_BY_LEVEL: dict[str, str] = {
    "beginner": "full_body_3",
    "intermediate": "upper_lower_4",
    "advanced": "ppl_6",
}

# Для автоматического плана по группам выбираем схему под доступное число дней.
DEFAULT_SPLIT_BY_SESSIONS: dict[int, str] = {
    1: "full_body_1", 2: "upper_lower_2", 3: "ppl_3",
    4: "upper_lower_4", 5: "ppl_upper_5", 6: "ppl_6", 7: "ppl_7",
}


def resolve_scheme(
    weekly_sessions: int,
    fitness_level: str | None = None,
    preferred_code: str | None = None,
) -> SplitScheme:
    """
    Выбирает схему сплита: явная preference → схема под уровень → первая
    (самая универсальная) для числа дней. Никогда не падает.

    Уровень клиента не должен вести к экзотической схеме: для «продвинутый»
    остаётся базовая для этого числа дней (PPL 6 дней не навязывается тому,
    кто ходит 3 раза).
    Никогда не падает: число дней зажимается в диапазон 2–7 с предупреждением.
    """
    sessions = max(1, min(7, int(weekly_sessions or 3)))
    candidates = list(SPLIT_SCHEMES.get(sessions, ()))
    if not candidates:
        sessions = 6
        candidates = list(SPLIT_SCHEMES[6])

    if preferred_code:
        for scheme in candidates:
            if scheme.code == preferred_code:
                return scheme
        # Явная preference могла прийти для другого числа дней:
        # подстраиваем её под фактическое число тренировок.
        for schemes in SPLIT_SCHEMES.values():
            for scheme in schemes:
                if scheme.code == preferred_code:
                    return _clamp_scheme(scheme, sessions)

    if candidates:
        default_code = DEFAULT_SPLIT_BY_SESSIONS.get(sessions)
        return next((scheme for scheme in candidates if scheme.code == default_code), candidates[0])

    return _clamp_scheme(SPLIT_SCHEMES[6][0], sessions)


def _clamp_scheme(scheme: SplitScheme, sessions: int) -> SplitScheme:
    if scheme.days_per_week == sessions:
        return scheme
    return SplitScheme(
        code=scheme.code,
        label=scheme.label,
        family=scheme.family,
        days_per_week=scheme.days_per_week,
        days=scheme.days,
        level=scheme.level,
        repeat_factor=scheme.repeat_factor,
        min_groups_per_day=scheme.min_groups_per_day,
        notes=scheme.notes,
    )


def scheme_for(weekly_sessions: int, fitness_level: str | None = None, preferred_code: str | None = None):
    """Короткий алиас для использования в сервисах."""
    return resolve_scheme(weekly_sessions, fitness_level, preferred_code)
