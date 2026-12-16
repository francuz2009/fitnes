"""
Сущностные дубли: «одно и то же упражнение» по канонической паре.

Проблема: в каталоге много упражнений-синонимов:
    «Жим штанги лёжа» (штанга) и «Жим гантелей лёжа» (гантели) — базовый жим;
    «Подтягивания» и «Подтягивания с поддержкой бандажа» — вертикальная тяга.
План не должен дважды закрывать одну и ту же «роль» — ни в одном дне, ни
в двух подряд идущих днях для базовых движений.

Как определяется дубль:
  1) `canonical_key(name)` — нормализованное имя со схлопыванием слов
     снаряда (штанга/гантели/блок → «снаряд») и лишних модификаторов;
  2) `role_key(exercise)` — «главная gross-группа + категория паттерна».
Дубль = совпадение `canonical_key` ИЛИ совпадение `role_key` у базовых
упражнений в пределах дня / соседних дней.

Функции детерминированные; тестируются в `tests/test_similarity.py`.
"""
from __future__ import annotations

import re

# Слова снаряда/положения, которые не меняют «роль» упражнения.
_EQUIPMENT_WORDS = {
    "штанга", "штанги", "штангой", "гантели", "гантелей", "гантелями", "гантель",
    "гиря", "гирей", "гирями", "блок", "блока", "блоке", "блоком", "кроссовер",
    "тренажёр", "тренажере", "тренажёре", "тренажёра", "машина", "машине",
    "смите", "смита", "резинка", "резинкой", "резинки", "лента", "лентой", "ленты",
    "пол", "полу", "пола", "стоя", "сидя", "лёжа", "лежа", "лежа",
    "одной", "одно", "двумя", "попеременно", "попеременный", "попеременное", "попеременные",
    "правой", "левой", "рукой", "руками", "ногой", "ногами",
    # предлоги и частицы — не смысл упражнения
    "на", "в", "у", "с", "со", "по", "из", "для", "и", "от", "к", "о", "об",
    "верхней", "верхнего", "нижней", "нижнего", "полу", "пола",
}

# Слова, которые не входят в «роль»: заголовки стиля, названия программ.
_STYLE_WORDS = {"продвинутый", "продвинутое", "новичок", "новичка", "профессиональный"}

# Категория паттерна — то, что делает упражнение «ролью».
_CATEGORY_BY_PATTERN: dict[str, str] = {
    "squat": "squat", "hinge": "hinge", "lunge": "lunge",
    "horizontal_push": "push", "vertical_push": "push", "fly": "fly",
    "horizontal_pull": "pull", "vertical_pull": "pull",
    "curl": "biceps_curl", "extension": "triceps_extension",
    "crunch": "core", "plank": "core", "rotation": "core", "leg_raise": "core",
    "calf_raise": "calf", "shrug": "shrug", "carry": "carry", "isolation": "isolation",
}

_CYRILLIC = re.compile(r"[А-Яа-яЁё]")
_PUNCT = re.compile(r"[^\w\s]+", re.UNICODE)
_MULTI = re.compile(r"\s+")

# Эквивалентные названия «роли» — латинскую раскладку терли в кэш.
_ROLE_WORDS = {
    "жим": "жим", "жимы": "жим", "press": "жим", "presses": "жим",
    "тяга": "тяга", "тяги": "тяга", "тянущий": "тяга", "тяговое": "тяга", "тяг": "тяга",
    "присед": "присед", "приседания": "присед", "приседание": "присед",
    "выпад": "выпад", "выпады": "выпад", "выпадом": "выпад",
    "разводка": "разводка", "разводки": "разводка", "разведение": "разводка", "сведение": "разводка",
    "подтягивания": "подтягивания", "подтягивание": "подтягивания",
    "сгибание": "сгибание", "сгибания": "сгибание", "разгибание": "разгибание", "разгибания": "разгибание",
    "подъём": "подъём", "подъем": "подъём", "подъёмы": "подъём", "поднятие": "подъём",
    "скручивания": "пресс", "скручивание": "пресс", "пресс": "пресс",
    "махи": "махи", "мах": "махи", "разведения": "махи",
    "ото": "ото", "планка": "планка", "планку": "планка",
}

# Основа слова + ключ (синонимы сводятся к одному ключу).
_STEM_WORDS = (
    ("жим", "жим"), ("press", "жим"),
    ("тяг", "тяга"), ("row", "тяга"),
    ("присед", "присед"), ("squat", "присед"),
    ("выпад", "выпад"), ("lunge", "выпад"),
    ("разводк", "разводка"), ("разведен", "разводка"), ("сведен", "разводка"), ("fly", "разводка"),
    ("подтяг", "подтягивания"), ("pull", "подтягивания"), ("chin", "подтягивания"),
    ("сгибан", "сгибание"), ("curl", "сгибание"),
    ("разгибан", "разгибание"), ("extension", "разгибание"),
    ("подъем", "подъём"), ("подъ", "подъём"), ("подня", "подъём"), ("raise", "подъём"),
    ("скручив", "пресс"), ("скруч", "пресс"), ("пресс", "пресс"), ("crunch", "пресс"),
    ("мах", "махи"), ("fly", "разводка"),
    ("планк", "планка"), ("plank", "планка"),
    ("мост", "мост"), ("bridge", "мост"), ("thrust", "мост"),
    ("наклон", "наклон"), ("hinge", "наклон"), ("deadlift", "наклон"),
)


def _tokenize(name: str | None) -> list[str]:
    text = str(name or "").lower()
    text = text.replace("ё", "е").replace("«", " ").replace("»", " ")
    text = _PUNCT.sub(" ", text)
    return [token for token in _MULTI.split(text) if token]


def canonical_key(name: str | None) -> str:
    """
    Ключ «того же упражнения»: слова без снаряда/положения.

    «Жим штанги лёжа» и «Жим гантелей лёжа» → «жим» → ключ «жим».
    «Подтягивания» и «Подтягивания с поддержкой» → «подтягивания».
    """
    tokens = [
        _ROLE_WORDS.get(token, token)
        for token in _tokenize(name)
        if token not in _EQUIPMENT_WORDS and token not in _STYLE_WORDS and len(token) > 1
        and not token.isdigit()
    ]
    # Основа слова «жим», «жима», «жиму» → один ключ.
    normalized: list[str] = []
    for token in tokens:
        for stem, key in _STEM_WORDS:
            if token.startswith(stem):
                token = key
                break
        if token not in normalized:
            normalized.append(token)
    return " ".join(sorted(normalized))


def pattern_category(pattern: str | None) -> str:
    """Категория роли по паттерну движения."""
    return _CATEGORY_BY_PATTERN.get(str(pattern or "").lower(), "isolation")


def role_key(exercise: dict) -> tuple[str, str]:
    """Роль упражнения: главная gross-группа + категория паттерна."""
    groups = exercise.get("muscle_groups") or []
    group = groups[0] if groups else ""
    return group, pattern_category(exercise.get("movement_pattern"))


def same_role(a: dict, b: dict) -> bool:
    """
    Одна и та же роль упражнения.

    Совпадение «главная группа + категория паттерна» недостаточно:
    в скелете дня жим и разводка на грудь — РАЗНЫЕ роли, хотя обе «push/fly».
    Поэтому роль сравнивается по уточнённой категории
    (`push_horizontal` ≠ `push_vertical`, `fly` ≠ `push`) или по канону имени
    (снаряд схлопывается: «жим штанги» = «жим гантелей»).
    """
    if fine_role_key(a) == fine_role_key(b):
        return True
    key_a = canonical_key(a.get("name"))
    key_b = canonical_key(b.get("name"))
    return bool(key_a) and key_a == key_b


def fine_role_key(exercise: dict) -> tuple[str, str]:
    """Уточнённая роль: группа + конкретная категория (с учётом направления)."""
    groups = exercise.get("muscle_groups") or []
    group = groups[0] if groups else ""
    pattern = str(exercise.get("movement_pattern") or "").lower()
    return group, pattern


def slot_match_score(exercise: dict, slot) -> int:
    """
    Насколько упражнение подходит слоту программы (0 — не подходит).

    Слот — `ProgramSlot` из `slot_catalog.py`: группа, паттерн, ключевые слова,
    инвентарь. Сравнение идёт по названию, английскому оригиналу и паттерну,
    поэтому «Тяга горизонтального блока сидя» находится как
    «Горизонтальная тяга на блоке».
    """
    groups = [str(g).lower() for g in (exercise.get("muscle_groups") or [])]
    if slot.group not in groups:
        return 0
    text = " ".join(
        [
            str(exercise.get("name") or "").lower(),
            str(exercise.get("original_name_en") or "").lower(),
        ]
    )
    equipment = [str(e).lower() for e in (exercise.get("equipment") or [])]
    score = 1  # группа совпала
    pattern_ok = (
        bool(slot.pattern)
        and str(exercise.get("movement_pattern") or "").lower() == slot.pattern
    )
    if pattern_ok:
        score += 4
    elif slot.pattern and not slot.keywords:
        # Если паттерн обязателен и слова нет — это другое движение.
        return 0
    if slot.keywords:
        hits = sum(1 for kw in slot.keywords if kw.lower() in text)
        if hits == 0:
            # Слова нет: принимаем только при точном паттерне (перевод мог
            # не сохранить исходную формулировку).
            if not pattern_ok:
                return 0
        else:
            # Одно ключевое слово — это ещё не «нужное движение»:
            # «Отжимания с концентрацией над головой» ≠ «жим гантелей сидя».
            # Нужно минимум половина ключевых слов (но не больше 2).
            required = 1 if len(slot.keywords) == 1 else 2
            if hits < required and not pattern_ok:
                return 0
            score += 3 * hits
    if slot.equipment:
        if not any(eq in slot.equipment for eq in equipment):
            # Инвентарь обязателен (жим гантелей ≠ жим штанги).
            return 0
        score += 2
    # Приоритет точного совпадения: «жим гантелей сидя» важнее
    # «жим гантелей сидя на коробке» и «жим одной рукой».
    if len(text.strip()) and len(text.strip()) <= len(str(slot.label)) + 6:
        score += 2
    return score


# Модификаторы названия: если есть в упражнении, но нет в слоте — это другое
# движение той же группы («приседания над головой» ≠ «приседания»).
_NEGATIVE_WORDS: tuple[str, ...] = (
    "смит", "smith",
    "наклонн", "наклон", "incline", "decline", "обратн",
    "ляг", "лёжа", "лежа", "lying",
    "колен", "kneeling",
    "прыж", "jump",
    "над голов", "за голов", "behind neck",
    "развод", "разведен", "raising",
    "одн", "single", "one arm", "одной",
    "поперемен", "alternate", "alternating",
    "полу", "floor",
    "полный", "глубок", "wide grip", "широк хват", "узким хват", "close grip",
    "сумо", "sumo",
    "пистолет", "pistol",
    "дефицит", "deficit",
)


def is_canonical_name(exercise: dict, slot) -> bool:
    """
    Каноничное название для слота: нет «модификаторов» (наклонная, лёжа,
    смит, одной рукой, …), которых нет в названии самого слота.
    При равенстве скора выбирается каноничное движение.
    """
    text = " ".join(
    [
        str(exercise.get("name") or "").lower(),
        str(exercise.get("original_name_en") or "").lower(),
    ]
    )
    slot_text = " ".join(
        [
            str(getattr(slot, "label", "") or "").lower(),
            " ".join(str(word) for word in getattr(slot, "keywords", ())).lower(),
        ]
    )
    return not any(
        word in text and word not in slot_text for word in _NEGATIVE_WORDS
    )
