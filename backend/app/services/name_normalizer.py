"""
Нормализация названий упражнений каталога.

Проблема (найдено на данных): после LLM-переводов в названиях встречаются
латиница, «склейки» и мусорные термины:
    «Попеременно Renegade Row», «Растяжка upper body сидя»,
    «Жим EZ-баром узким хватом», «Тренажёр Атласа» (Atlas Stone Trainer).

Что делает модуль:
  1) убирает переводческие артефакты (латиница в скобках, лишние пробелы, «аŀ»);
  2) переводит оставшиеся английские термины из словаря (gym-термины);
  3) применяет ручной словарь исправлений (`EXERCISE_NAME_FIXES`) для
     названий, которые llm перевёл неправильно (399 записей просмотрены вручную
     на данных клиента).

Функция `normalize_exercise_name` чистый и детерминированный (тестируемо).
Скрипт `fix_exercise_names.py` применяет её к БД и пишет отчёт.
"""
from __future__ import annotations

import re

from app.services.split_templates import MUSCLE_GROUP_LABELS

# ─── Термины: английское слово → русский эквивалент ─────────────────────────
# Порядок не важен, замена по границам слов (case-insensitive).
TERM_MAP: dict[str, str] = {
    # движения
    "bench press": "жим лёжа",
    "chest press": "жим на грудь",
    "shoulder press": "жим на плечи",
    "military press": "армейский жим",
    "overhead press": "жим над головой",
    "leg press": "жим ногами",
    "cable fly": "разводка на блоке",
    "lateral raise": "махи в сторону",
    "front raise": "подъём перед собой",
    "bicep curl": "сгибание на бицепс",
    "biceps curl": "сгибание на бицепс",
    "hammer curl": "сгибание «молот»",
    "tricep extension": "разгибание на трицепс",
    "calf raise": "подъём на носки",
    "hip thrust": "подъём таза",
    "glute bridge": "ягодичный мост",
    "push-up": "отжимания",
    "push up": "отжимания",
    "pushup": "отжимания",
    "pull-up": "подтягивания",
    "pull up": "подтягивания",
    "pullup": "подтягивания",
    "chin-up": "подтягивания обратным хватом",
    "sit-up": "подъём корпуса",
    "sit up": "подъём корпуса",
    "pull through": "протяжка",
    "renegade row": "тяга в упоре (Renegade Row)",
    # молекулярные
    "push": "жим", "press": "жим", "presses": "жимы", "pull": "тяга", "row": "тяга",
    "squat": "присед", "flyes": "разводка", "fly": "разводка", "curl": "сгибание",
    "extension": "разгибание", "crunch": "скручивание", "plank": "планка",
    "lunge": "выпад", "deadlift": "становая", "dip": "отжимание", "dips": "отжимания",
    "raise": "подъём", "raises": "подъёмы", "rotation": "ротация", "carry": "переноска",
    "walk": "ходьба", "run": "бег", "jog": "бег", "step": "шаг",
    # инвентарь
    "barbell": "со штангой", "dumbbell": "гантели", "dumbbells": "гантели",
    "kettlebell": "гиря", "cable": "блок", "machine": "тренажёр", "bench": "скамья",
    "band": "резинка", "bands": "резинка", "resistance": "резинка", "ez": "EZ",
    "ez-bar": "EZ-грифом", "ez bar": "EZ-грифом", "bodyweight": "своим весом",
    # прочее
    "chest": "грудь", "back": "спина", "shoulder": "плечо", "arm": "рука",
    "leg": "нога", "core": "кор", "abs": "пресс", "upper": "верх", "lower": "низ",
    "body": "тело", "full": "всё", "weighted": "с весом", "assisted": "с помощью",
    "incline": "на наклонной", "decline": "на обратной наклонной", "seated": "сидя",
    "standing": "стоя", "lying": "лёжа", "kneeling": "на коленях", "alternate": "попеременно",
    "alternating": "попеременно", "single": "одной", "reverse": "обратный",
    "close": "узкий", "wide": "широкий", "grip": "хват", "overhead": "над головой",
}
# Служебные токены, которые в RU-названии не нужны.
# Гимназические термины, которые не должны переводиться словом к слову.
_GLOSSARY_FIRST = [
    # (en-фраза для замены, RU)
    ("barbell bench press", "Жим штанги лёжа"),
    ("incline barbell bench press", "Жим штанги на наклонной скамье"),
    ("decline barbell bench press", "Жим штанги на наклонной вниз"),
    ("dumbbell bench press", "Жим гантелей лёжа"),
    ("bench press", "Жим лёжа"),
    ("lat pulldown", "Тяга верхнего блока"),
    ("cable row", "Тяга блока"),
    ("seated cable row", "Тяга блока сидя"),
    ("ez-bar curl", "Сгибание EZ-грифом"),
    ("ez bar curl", "Сгибание EZ-грифом"),
    ("dumbbell flyes", "Разводка гантелей"),
    ("dumbbell fly", "Разводка гантелей"),
    ("cable fly", "Разводка на блоке"),
    ("standing calf raise", "Подъём на носки стоя"),
    ("seated calf raise", "Подъём на носки сидя"),
    ("pallof press", "Паллоф-пресс"),
    ("kettlebell swing", "Махи гирей"),
    ("upper body stretch", "Растяжка верха тела"),
    ("weighted dip", "Отжимание с весом"),
    ("weighted pull-up", "Подтягивание с весом"),
    ("resistance band", "резинка"),
]
_GLOSSARY_FIRST += [
    # типовые слова, нужные для автоматического перевода названий
    ("ab crunch machine", "Скручивания в тренажёре"),
    ("ab roller", "Ролик для пресса"),
    ("adductor", "Сведение ног"),
    ("air bike", "Велосипед (Air Bike)"),
    ("all fours quad stretch", "Растяжка квадрицепса на четвереньках"),
    ("alternate heel touchers", "Попеременные касания пяток"),
    ("alternate incline dumbbell curl", "Попеременное сгибание на бицепс на наклонной"),
    ("alternate leg diagonal bound", "Прыжковый выпад попеременно"),
    ("alternating cable shoulder press", "Жим на плечи на блоке попеременно"),
    ("alternating deltoid raise", "Попеременное разведение гантелей в стороны"),
    ("alternating hang clean", "Подъём на грудь с виса попеременно"),
    ("ankle circles", "Круговые движения стопами"),
    ("ankle on the knee", "Растяжка с опорой стопы на колено"),
    ("anterior tibialis-smr", "Миофасциальный релиз передней большеберцовой"),
    ("arm circles", "Круговые движения руками"),
    ("around the worlds", "Круговые разведения гантелей («вокруг света»)"),
    ("atlas stone trainer", "Атлас-камень (тренажёр)"),
    ("atlas stones", "Атлас-камни"),
    ("backward drag", "Тяга-перетаскивание назад"),
    ("backward medicine ball throw", "Бросок медбола назад"),
    ("balance board", "Упражнения на балансировочной доске"),
    ("band assisted pull-up", "Подтягивания с резинкой"),
    ("band good morning", "Наклон «доброе утро» с резинкой"),
    ("band hip adductions", "Приведение бедра с резинкой"),
    ("band pull apart", "Разведение рук с резинкой"),
    ("band skull crusher", "Французский жим с резинкой"),
    ("barbell curls lying against an incline", "Сгибание рук со штангой лёжа на наклонной"),
    ("barbell deadlift", "Становая тяга со штангой"),
    ("barbell hack squat", "Гак-приседания со штангой"),
    ("barbell incline shoulder raise", "Подъём плеч на наклонной со штангой"),
    ("barbell lunge", "Выпады со штангой"),
    ("barbell rear delt row", "Тяга штанги к задним дельтам"),
    ("barbell shrug", "Шраги со штангой"),
    ("barbell side split squat", "Боковые приседания со штангой"),
    ("cable crossover", "Кроссовер на блоке"),
    ("cable incline triceps extension", "Разгибание на трицепс на наклонной на блоке"),
    ("cable lying triceps extension", "Разгибание на трицепс на блоке лёжа"),
    ("cable rope overhead triceps extension", "Разгибание рук на трицепс на блоке с канатом"),
    ("cable seated crunch", "Скручивания на блоке сидя"),
    ("concentration curls", "Сгибание на бицепс концентрацией"),
    ("close-grip dumbbell press", "Жим гантелей узким хватом"),
    ("close-grip ez-bar curl with band", "Сгибание рук с EZ-штангой узким хватом с резинкой"),
    ("close-grip ez-bar press", "Жим EZ-штанги узким хватом"),
    ("cross body hammer curl", "Сгибание рук «молот» через корпус"),
    ("decline dumbbell bench press", "Жим гантелей на наклонной вниз"),
    ("dumbbell biceps curl", "Сгибание рук с гантелями на бицепс"),
    ("dumbbell flyes", "Разводка гантелей"),
    ("dumbbell incline press", "Жим гантелей на наклонной скамье"),
    ("dumbbell rear delt raise", "Разведение на заднюю дельту"),
    ("dumbbell shoulder press", "Жим гантелей сидя"),
    ("dumbbell shrug", "Шраги с гантелями"),
    ("dumbbell romanian deadlift", "Румынская тяга с гантелями"),
    ("barbell romanian deadlift", "Румынская тяга со штангой"),
    ("ez-bar curl", "Сгибание рук с EZ-штангой"),
    ("ez-bar skullcrusher", "Французский жим с EZ-штангой"),
    ("finger curls", "Сгибание пальцев (хват)"),
    ("flat bench leg pull-in", "Подтягивание ног на скамье"),
    ("french press", "Французский жим"),
    ("front plate raise", "Подъём блина перед собой"),
    ("glute ham raise", "Разгибание на ягодично-бедренном тренажёре"),
    ("good morning off pins", "Наклон «доброе утро» с упоров"),
    ("hammer curls", "Сгибание рук «молот»"),
    ("incline cable chest press", "Жим на грудь на блоке на наклонной"),
    ("incline cable flye", "Разводка на блоке на наклонной"),
    ("lat pulldown", "Тяга верхнего блока к груди"),
    ("leg extensions", "Разгибание ног"),
    ("leg press", "Жим ногами"),
    ("lying leg curls", "Сгибание ног лёжа"),
    ("lying leg curl", "Сгибание ног лёжа"),
    ("lying rear delt raise", "Разведение на заднюю дельту лёжа"),
    ("machine bench press", "Жим в тренажёре от груди"),
    ("narrow stance leg press", "Жим ногами узкой постановкой"),
    ("olympic squat", "Приседания со штангой"),
    ("one arm dumbbell bench press", "Жим гантелей лёжа одной рукой"),
    ("one arm dumbbell preacher curl", "Сгибание на бицепс одной рукой на скамье Скотта"),
    ("pallof press", "Паллоф-пресс"),
    ("preacher hammer dumbbell curl", "Сгибание «молот» на скамье Скотта"),
    ("reverse machine flyes", "Разведение на заднюю дельту в тренажёре"),
    ("seated cable rows", "Тяга горизонтального блока"),
    ("seated close-grip concentration barbell curl", "Сгибание рук со штангой сидя узким хватом"),
    ("seated dumbbell press", "Жим гантелей сидя"),
    ("seated leg curl", "Сгибание ног сидя"),
    ("side lateral raise", "Разведение гантелей в стороны"),
    ("sit-up", "Подъём корпуса"),
    ("smith machine bent over row", "Тяга штанги в наклоне в Смите"),
    ("standing alternating dumbbell press", "Попеременный жим гантелей стоя"),
    ("standing dumbbell press", "Жим гантелей стоя"),
    ("standing leg curl", "Сгибание ног стоя"),
    ("barbell hip thrust", "Подъём таза со штангой"),
    ("barbell glute bridge", "Ягодичный мост со штангой"),
    ("calf press", "Жим ногами на икры"),
    ("calf press on the leg press machine", "Жим ногами на икры"),
    ("barbell seated calf raise", "Подъём на носки сидя"),
    ("seated calf raise", "Подъём на носки сидя"),
    ("smith machine calf raise", "Подъём на носки в Смите"),
    ("smith machine squat", "Приседания в Смите"),
    ("smith machine leg press", "Жим ногами в Смите"),
    ("box squat", "Приседания на скамью (бокс)"),
    ("trap bar deadlift", "Становая тяга с трап-грифом"),
    ("hyperextension", "Гиперэкстензия"),
]

_DROP_TOKENS = {"the", "of", "with", "on", "in", "at", "and", "a", "an", "to"}

# Известные английские аббревиатуры, которые остаются латиницей.
_KEEP_UPPER = {"EZ", "EZ-бар", "EZ-штангой", "EZ-штанга", "T", "V", "X", "AMRAP", "RIR", "RPE", "IPF", "JM", "TRX", "3D"}

_CYRILLIC = re.compile(r"[А-Яа-яЁё]")
_LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z\-']*")
_MULTISPACE = re.compile(r"\s+")
# Фраза из 2–3 слов: заменяется целиком, пока ни одного русского слова нет.
_EN_PHRASE = re.compile(
    r"^\s*(?:[A-Za-z][A-Za-z\-']*\s*){1,3}(?:\(([^)]*)\))?\s*$"
)
_BRACKET_EN = re.compile(r"\s*\([A-Za-z][A-Za-z\s\-']*\)\s*")
_MIXED_BROKEN = re.compile(r"[a-zA-Z][а-яА-ЯёЁ]|[а-яА-ЯёЁ][a-zA-Z]")
_glued_latin = re.compile(r"[A-Za-z]{2,}")

# ─── Ручные исправления (проверены на данных) ───────────────────────────────
# Ключ — нормализованный ключ (нижний регистр, одиночные пробелы).
EXERCISE_NAME_FIXES: dict[str, str] = {
    # перевод «молот» и бицепс
    "попеременно сгибание молот": "Сгибание рук «молот»",
    "попеременно сгибание молот обратным хватом": "Сгибание рук «молот» обратным хватом",
    "попеременно сгибание на бицепс": "Попеременное сгибание на бицепс",
    # жимы / плечи
    "жим гантелей арнольда": "Жим Арнольда",
    "жим гантелей над головой": "Жим гантелей над головой",
    "поднятие гантелей над головой": "Подъём гантелей над головой",
    "продвинутый жим гирями": "Жим гирей над головой",
    "жим гирями": "Жим гирей",
    # спина / тяги
    "попеременно жим штанги в наклоне": "Тяга гантели в наклоне попеременно",
    "попеременно renegade row": "Тяга гантели в упоре (Renegade Row)",
    "попеременно подтягивания": "Подтягивания попеременно",
    "тяга axle": "Тяга AXLE-грифа",
    # ноги
    "приседания": "Приседания со штангой",
    "подъём гантелей на бедро": "Подъём гантелей на бёдра (мостик)",
    "отжимания на бёдрах": "Отжимания с опорой на бёдра",
    "попеременно жим ногами диагонально": "Жим ногами диагонально, попеременно",
    "попеременно жим ногами на полу": "Жим ногами на полу, попеременно",
    "жим ногами": "Жим ногами",
    # пресс / кор
    "пресс в невесомости": "Anti-Gravity Press (пресс в невесомости)",
    "на колено": "Махи ногой в упоре на колено",
    # тренажёры и снаряды
    "тренажёр атласа": "Атлас-камень (тренажёр)",
    "растяжка upper body сидя": "Растяжка верха тела сидя",
    # Каноничные названия движений недельной программы (EN → RU по смыслу).
    # Переведены вручную: Llama/словарный перевод давал «Жим штанги в наклоне»
    # для Barbell Hip Thrust и «Подтягивания» для Band Good Morning.
    "romaniana deadlift": "Румынская тяга",
    "romanian deadlift": "Румынская тяга",
    "seated cable rows": "Горизонтальная тяга на блоке",
    "goblet squat": "Гоблет-приседание",
    "leg press": "Жим ногами",
    "seated leg curl": "Сгибание ног сидя",
    "lying leg curls": "Сгибание ног лёжа",
    "wide-grip lat pulldown": "Тяга верхнего блока к груди",
    "barbell full squat": "Приседания со штангой",
    "barbell squat": "Приседания со штангой",
    "dumbbell bench press": "Жим гантелей лёжа",
    "alternate incline dumbbell curl": "Попеременное сгибание на бицепс на наклонной",
    "cable rope overhead triceps extension": "Разгибание рук на блоке с канатом",
    "low cable triceps extension": "Разгибание рук на блоке с прямым грифом",
    "concentration curls": "Сгибание рук на бицепс одной рукой (концентрация)",
    "cross body hammer curl": "Сгибание рук «молот» через корпус",
    "dumbbell biceps curl": "Сгибание рук с гантелями на бицепс",
    "cable rear delt fly": "Разведение на заднюю дельту на блоке",
    "lying rear delt raise": "Разведение на заднюю дельту лёжа",
    "calf press on the leg press machine": "Жим ногами на икры",
    "barbell seated calf raise": "Подъём на носки сидя со штангой",
    "barbell hip thrust": "Подъём таза со штангой",
    "barbell glute bridge": "Ягодичный мост со штангой",
    "machine bench press": "Жим в тренажёре от груди",
    "lever chest press": "Жим от груди в тренажёре",
    "leverage chest press": "Жим от груди в тренажёре",
    "incline chest supported barbell row": "Тяга штанги с упором грудью",
    "alternating deltoid raise": "Разведение гантелей в стороны попеременно",
    "alternating cable shoulder press": "Жим на плечи на блоке попеременно",
    "dumbbell shoulder press": "Жим гантелей сидя",
    "seated dumbbell press": "Жим гантелей сидя",
    "standing dumbbell press": "Жим гантелей стоя",
    "barbell ab rollout": "Выкатывание штанги для пресса",
    "seated dumbbell curl": "Сгибание на бицепс с гантелями сидя",
    "seated dumbbell inner biceps curl": "Сгибание на бицепс с гантелями сидя внутрь",
    "seated dumbbell palms-down wrist curl": "Сгибание запястий с гантелями ладонями вниз",
    "seated dumbbell palms-up wrist curl": "Сгибание запястий с гантелями ладонями вверх",
    "wide-grip lat pulldown": "Тяга верхнего блока к груди",
    "decline dumbbell bench press": "Жим гантелей лёжа на наклонной вниз",
    "incline dumbbell press": "Жим гантелей на наклонной скамье",
    "band good morning": "Наклон «доброе утро» с резинкой",
    "lp calf press": "Жим ногами на икры",
    # английские остатки
    "бурpees": "Бёрпи",
    "burpee": "Бёрпи",
    "кружева": "Велосипед (Air Bike)",
    "кроссовер crunch с блоком cable с боковыми поворотами": "Кроссовер-скручивание с боковыми поворотами",
}


def _name_key(name: str) -> str:
    """Ключ для поиска в ручных исправлениях."""
    lowered = str(name or "").strip().lower()
    lowered = _MULTISPACE.sub(" ", lowered)
    return lowered


def _replace_terms(text: str) -> str:
    """Переводит оставшиеся английские термины (по границам слов)."""
    def _sub(match: re.Match) -> str:
        token = match.group(0)
        if token in _KEEP_UPPER or token.upper() in {k.upper() for k in _KEEP_UPPER}:
            return token
        rus = TERM_MAP.get(token.lower())
        if rus is None:
            return token
        # Сохранение заглавной буквы, если токен её имел.
        if token[0].isupper() and match.start() == 0:
            return rus.capitalize()
        return rus

    text = _LATIN_WORD.sub(_sub, text)
    # Склейки вида «Бурpees», «Мilling»: латиница внутри кириллического слова.
    return _glued_latin.sub(_sub, text)


def _has_latin(text: str) -> bool:
    return bool(_LATIN_WORD.search(text or ""))


def normalize_exercise_name(name: str | None) -> tuple[str, bool]:
    """
    Нормализует название упражнения.

    Возвращает (новое_название, было_ли_изменено). Никогда не возвращает
    пустую строку: если после очисток ничего не осталось — исходное имя
    (лучше кривое имя, чем пустое поле в карточке упражнения).
    """
    original = str(name or "").strip()
    if not original:
        return "", False

    fixed = EXERCISE_NAME_FIXES.get(_name_key(original))
    if fixed:
        return fixed, fixed != original

    # Полностью английское название («Barbell Bench Press»): переводим фразу
    # целиком и только при уверенном переводе — иначе оставляем как есть,
    # чтобы не получить «Resistance резинка chest жим».
    if not _CYRILLIC.search(original):
        translated = _translate_en_phrase(original)
        if translated:
            return translated, translated != original
        # Не переводим незнакомое — убираем только скобки/двойные пробелы.
        return strip_latin_brackets(original)

    text = _BRACKET_EN.sub(" ", original)  # «(Pull Through)», «(push)»
    text = _replace_terms(text)
    text = _MULTISPACE.sub(" ", text).strip(" -–—,.;:")
    if not text:
        return original, False
    if text and text[0].islower():
        text = text[0].upper() + text[1:]
    return text, text != original


def _translate_en_phrase(phrase: str) -> str | None:
    """EN → RU по фразам и словам; None, если перевод неполный."""
    match = _EN_PHRASE.match(phrase)
    if not match:
        return None
    words = re.findall(r"[A-Za-z][A-Za-z\-']*", phrase)
    lowered = [word.lower() for word in words]
    if not lowered:
        return None

    english = " ".join(lowered)
    for phrase_key, rus in _GLOSSARY_FIRST:
        if english == phrase_key:
            return rus

    # Словарь по словам, пропуская служебные.
    translated: list[str] = []
    for word in lowered:
        if word in _DROP_TOKENS:
            continue
        rus = TERM_MAP.get(word)
        if rus is None:
            return None  # хотя бы одно слово неизвестно — не переводим
        translated.append(rus)
    if len(translated) < 1:
        return None
    result = " ".join(translated)
    result = result[0].capitalize() + result[1:]
    return result


def strip_latin_brackets(name: str | None) -> tuple[str, bool]:
    """Убирает только латинские вставки в скобках и двойные пробелы."""
    original = str(name or "").strip()
    text = _BRACKET_EN.sub(" ", original)
    text = _MULTISPACE.sub(" ", text).strip()
    if not text:
        return original, False
    return text, text != original


def needs_fixing(name: str | None) -> bool:
    """Требует ли название нормализации (латиница/мусор)."""
    return _has_latin(name) or _name_key(name or "") in EXERCISE_NAME_FIXES


def short_display_name(name: str | None, equipment: list[str] | None = None) -> str:
    """
    Короткое имя для плана: «Приседания со штангой (штанга)».

    Инвентарь добавляется, только если название не упоминает его:
    иначе одно и то же упражнение разных снарядов в плане не различить.
    """
    base = normalize_exercise_name(name)[0].strip()
    if not equipment:
        return base
    equipment_ru = {
        "dumbbells": "гантели",
        "other": "",
        "body only": "своё тело",
        "bodyweight": "своё тело",
        "barbell": "штанга",
        "dumbbell": "гантели",
        "kettlebells": "гиря",
        "cable": "блок",
        "machine": "тренажёр",
        "bands": "резинка",
        "resistance band": "резинка",
        "e-z curl bar": "EZ-штанга",
        "exercise ball": "мяч",
        "medicine ball": "медбол",
        "foam roll": "ролл",
    }
    labels = [equipment_ru.get(str(item).strip().lower(), str(item)) for item in equipment if item]
    if not labels:
        return base
    label = labels[0]
    lowered = base.lower()
    stems = {
        "штанга": ("штанг", "гриф", "ez"),
        "гантели": ("гантел", "гант", "двуглав"),
        "гиря": ("гир",),
        "блок": ("блок", "кроссовер"),
        "тренажёр": ("тренажёр", "тренажер"),
        "резинка": ("резинк", "лент", "банд"),
        "своё тело": ("своё тело", "своим весом", "вес тела", "брусь", "турник", "перекладин"),
    }
    if any(stem in lowered for stem in stems.get(label, (label.lower(),))):
        return base
    return f"{base} ({label})"
