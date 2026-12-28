"""Определение детального паттерна по однозначным названиям упражнений."""
import re

KNOWN_PATTERNS = frozenset({
    "squat", "hinge", "lunge", "horizontal_push", "vertical_push",
    "horizontal_pull", "vertical_pull", "fly", "curl", "extension",
    "leg_raise", "calf_raise", "crunch", "plank", "rotation", "shrug", "carry",
})
LEGACY_PATTERNS = frozenset({"", "compound", "isolation", "push", "pull"})

_RULES = (
    (r"calf raise|подъем\w* на носки|жим ногами на икры", "calf_raise"),
    # В планировщике leg_raise используется для изоляции ног.
    (r"leg curl|leg extension|сгибани\w* ног|разгибани\w* ног", "leg_raise"),
    (r"romanian deadlift|deadlift|румынск\w* тяг|становая тяг|hip thrust|glute bridge|ягодичн\w* мост", "hinge"),
    (r"lunge|split squat|выпад|сплит-присед|болгарск\w* присед", "lunge"),
    (r"leg press|жим ногами|\bsquat\b|присед", "squat"),
    (r"lat pull.?down|pull.?up|chin.?up|подтягивани|тяга верхн\w* блок", "vertical_pull"),
    (r"shoulder press|overhead press|жим над головой|жим на плечи|армейск\w* жим", "vertical_push"),
    (r"bench press|chest press|push.?up|жим от груди|жим (?:штанги |гантелей )?л[её]жа|отжимани\w* от пола", "horizontal_push"),
    (r"(?<!upright )\brow\b|тяга (?:горизонтальн|нижн|гребл)|тяга (?:штанги|гантели).*в наклоне", "horizontal_pull"),
    (r"lateral raise|chest fly|dumbbell fly|reverse fly|разведени\w* гантелей в стороны|разводк\w* на грудь", "fly"),
    (r"biceps? curl|сгибани\w* рук на бицепс", "curl"),
    (r"triceps? extension|triceps? pushdown|разгибани\w* рук на трицепс", "extension"),
    (r"\bplank\b|планка", "plank"),
    (r"\bcrunch\b|скручивани\w* на пресс", "crunch"),
)


def infer_pattern(name: str, original_name: str | None = None) -> str | None:
    """Возвращает None для сложных и нераспознанных движений."""
    for candidate in (original_name, name):
        normalized = (candidate or "").lower().replace("ё", "е")
        if re.search(r"jump|handstand|\bto\b|high pull|upright row|прыж|рывок|на руках|с жимом", normalized):
            return None
        for pattern, result in _RULES:
            if re.search(pattern.replace("ё", "е"), normalized):
                return result
    return None


def can_backfill(pattern: str | None, source: str | None) -> bool:
    """Сохраняет ручную разметку и уже заполненные детальные паттерны."""
    return source == "free-exercise-db" and (pattern or "").strip().lower() in LEGACY_PATTERNS
