"""Импорт упражнений из free-exercise-db с русскими названиями и группировкой.

Запуск из каталога backend:

    python seed_from_free_exercise_db.py            # полный импорт
    python seed_from_free_exercise_db.py --limit 20 # пробный прогон

Скрипт идемпотентен: повторный запуск обновляет записи, найденные по
`original_name_en`, и не создаёт дублей.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field

from app.core.config import settings
from app.database import SessionLocal
from app.models import Exercise, ExerciseMedia
from app.services.exercise_descriptions_v1 import enrich_description
from app.services.exercise_movement_patterns_v1 import can_backfill, infer_pattern
from app.services.name_normalizer import normalize_exercise_name
from app.services.split_templates import muscle_groups_from_exercise

logger = logging.getLogger("seed_exercises")

EXERCISES_URL = (
    "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"
)
ASSET_BASE_URL = (
    "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"
)

LEVEL_MAP = {"beginner": "beginner", "intermediate": "intermediate", "expert": "advanced"}
TRANSLATION_URL = "http://localhost:11434/api/chat"
TRANSLATION_MODEL = settings.fast_model
TRANSLATION_BATCH = 5


class TranslatedItem(BaseModel):
    id: int
    russian_name: str = Field(min_length=1, max_length=120)


class TranslationBatch(BaseModel):
    translations: list[TranslatedItem] = Field(default_factory=list)


def is_cyrillic(text: str) -> bool:
    return bool(re.search(r"[А-Яа-яЁё]", text or ""))


def fetch_exercises() -> list[dict]:
    logger.info("Загрузка %s", EXERCISES_URL)
    request = Request(EXERCISES_URL, headers={"User-Agent": "fitness-ai/1.0"})
    with urlopen(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def translate_names(names: list[str]) -> dict[str, str]:
    """Пакетный перевод EN → RU через локальную модель Ollama."""
    import ollama

    result: dict[str, str] = {}
    for start in range(0, len(names), TRANSLATION_BATCH):
        batch = names[start:start + TRANSLATION_BATCH]
        prompt = (
            "Переведи названия фитнес-упражнений на русский естественным "
            "методическим языком. Ответь JSON по схеме.\n"
            + "\n".join(f"{index}. {name}" for index, name in enumerate(batch))
        )
        try:
            response = ollama.chat(
                model=TRANSLATION_MODEL,
                messages=[{"role": "user", "content": prompt}],
                format=_flatten_schema(TranslationBatch.model_json_schema()),
                options={"temperature": 0.1, "num_ctx": 2048, "num_predict": 800},
            )
            parsed = TranslationBatch.model_validate_json(
                response["message"]["content"]
            )
            for index, item in enumerate(parsed.translations):
                if 0 <= item.id < len(batch) and is_cyrillic(item.russian_name):
                    result[batch[item.id]] = item.russian_name.strip()
        except Exception as exc:  # noqa: BLE001 - перевод не должен ронять импорт
            logger.warning("перевод не удался (%d): %s", start, exc)
        time.sleep(0.3)
    return result


def _flatten_schema(schema: dict) -> dict:
    defs = schema.get("$defs", {})

    def resolve(node):
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].split("/")[-1]
                resolved = resolve(dict(defs.get(name, {})))
                resolved.update({k: v for k, v in node.items() if k != "$ref"})
                return resolved
            return {k: v for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [resolve(item) for item in node]
        return node

    return resolve(schema)


def build_record(raw: dict) -> dict:
    """Приводит запись free-exercise-db к полям модели Exercise."""
    name_ru, _ = normalize_exercise_name(raw.get("name", ""))
    primary = list(raw.get("primaryMuscles") or [])
    secondary = list(raw.get("secondaryMuscles") or [])
    if not is_cyrillic(name_ru):
        name_ru = raw["name"]
    groups = muscle_groups_from_exercise(primary, secondary)
    return {
        "name": name_ru[:200],
        "description": enrich_description(
            " ".join(raw.get("instructions") or []) or None, name_ru, raw.get("name"),
        ),
        "primary_muscles": primary,
        "equipment": [raw["equipment"]] if raw.get("equipment") else [],
        "movement_pattern": infer_pattern(name_ru, raw.get("name")),
        "difficulty_level": LEVEL_MAP.get(raw.get("level"), "intermediate"),
        "contraindications": [],
        "is_canonical": True,
        "variant_context": {
            "muscle_groups": groups,
            "secondary_muscles": secondary,
            "original_name_en": raw.get("name"),
            "source": "free-exercise-db",
            "license": "Unlicense",
        },
    }


def upsert(db, record: dict, images: list[str]) -> str:
    existing = None
    original = (record["variant_context"] or {}).get("original_name_en")
    if original:
        existing = (
            db.query(Exercise)
            .filter(Exercise.variant_context["original_name_en"].astext == original)
            .first()
        )
    if existing:
        source = (existing.variant_context or {}).get("source")
        if can_backfill(existing.movement_pattern, source) and record["movement_pattern"]:
            existing.movement_pattern = record["movement_pattern"]
        for field in ("name", "primary_muscles", "equipment",
                      "difficulty_level", "variant_context"):
            setattr(existing, field, record[field])
        existing.description = enrich_description(
            existing.description or record["description"], record["name"], original,
        )
        exercise = existing
        outcome = "updated"
    else:
        exercise = Exercise(**record)
        db.add(exercise)
        db.flush()
        outcome = "created"

    for index, image in enumerate(images[:2]):
        url = ASSET_BASE_URL + image
        media = (
            db.query(ExerciseMedia)
            .filter(
                ExerciseMedia.exercise_id == exercise.id,
                ExerciseMedia.url == url,
            )
            .first()
        )
        if media is None:
            db.add(ExerciseMedia(
                exercise_id=exercise.id,
                media_type="image",
                url=url,
                is_primary=index == 0,
            ))
    return outcome


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Импорт каталога упражнений")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--no-translate", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    records = fetch_exercises()
    if args.limit:
        records = records[: args.limit]

    if not args.no_translate:
        untranslated = [
            record["name"] for record in records
            if not is_cyrillic(normalize_exercise_name(record.get("name"))[0])
        ]
        translations = translate_names(untranslated)
        for record in records:
            translated = translations.get(record.get("name"))
            if translated:
                record["_translated"] = translated

    db = SessionLocal()
    stats = {"created": 0, "updated": 0, "skipped": 0}
    try:
        for raw in records:
            record = build_record(raw)
            translated = raw.get("_translated")
            if translated and not is_cyrillic(record["name"]):
                record["name"] = translated[:200]
            if not is_cyrillic(record["name"]):
                stats["skipped"] += 1
                continue
            outcome = upsert(db, record, list(raw.get("images") or []))
            stats[outcome] += 1
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("импорт прерван")
        return 1
    finally:
        db.close()

    print(
        f"создано: {stats['created']}, обновлено: {stats['updated']}, "
        f"пропущено: {stats['skipped']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
