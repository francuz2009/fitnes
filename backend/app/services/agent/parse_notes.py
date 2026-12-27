import re


def extract_limitations_from_text(notes: str) -> list[str]:
    """Сохраняет явно введённые ограничения по строкам или через точку с запятой."""
    if not notes or not notes.strip():
        return []
    labels = []
    for part in re.split(r"[;\n]+", notes):
        label = " ".join(part.strip().split()).lstrip("•- ").strip()
        if label and label.casefold() not in {item.casefold() for item in labels}:
            labels.append(label)
    return labels
