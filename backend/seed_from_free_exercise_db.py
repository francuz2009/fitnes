# seed_from_free_exercise_db.py
"""
Импорт упражнений из free-exercise-db (Unlicense) с переводом на русский.

Источник:
    https://github.com/yuhonas/free-exercise-db
    Лицензия: Unlicense (public domain)

Трёхэтапный перевод названий:
    1. Глоссарий (fitness_glossary.py) — детерминированно, без LLM.
    2. Кэш (translations_cache.json) — уже переведённые ранее.
    3. LLM (qwen2.5:3b через structured_chat) — только для редких комбинаций.

Использование:
    python seed_from_free_exercise_db.py --limit 5 --reset-cache --verbose
    python seed_from_free_exercise_db.py --verbose
    python seed_from_free_exercise_db.py --no-translate
    python seed_from_free_exercise_db.py --offline
"""
import argparse
import json
import logging
import re as _re
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from pydantic import BaseModel, Field
from sqlalchemy import or_

from app.core.config import settings
from app.database import SessionLocal
from app.models import Exercise, ExerciseMedia
from app.services.agent.fitness_glossary import (
    GLOSSARY,
    KNOWN_BAD_TRANSLATIONS,
)
from app.services.agent.llm_client import structured_chat

logger = logging.getLogger("seed_exercises")

# ─── Константы ───────────────────────────────────────────────────────────────

EXERCISES_JSON_URL = (
    "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"
)
IMAGE_BASE_URL = (
    "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"
)
CACHE_FILE = Path(__file__).resolve().parent / "translations_cache.json"

LEVEL_MAP = {
    "beginner": "beginner",
    "intermediate": "intermediate",
    "expert": "advanced",
}

TRANSLATION_OPTIONS = {
    "temperature": 0.1,
    "num_ctx": 2048,
    "num_predict": 800,
}

BATCH_SIZE = 5
BATCH_SLEEP_SEC = 0.5
MAX_TRANSLATION_RATIO = 3.5

_CYRILLIC_RE = _re.compile(r"[А-Яа-яЁё]")


# ─── Схемы для structured output ─────────────────────────────────────────────

class TranslatedItem(BaseModel):
    id: int
    russian_name: str = Field(min_length=1, max_length=120)


class TranslationBatch(BaseModel):
    translations: list[TranslatedItem] = Field(default_factory=list)


# ─── Утилиты ─────────────────────────────────────────────────────────────────

def is_cyrillic(text: str) -> bool:
    return bool(_CYRILLIC_RE.search(text or ""))


def load_cache(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except Exception as e:
        logger.warning("Не удалось прочитать кэш %s: %s", path, e)
    return {}


def save_cache(path: Path, cache: dict[str, str]) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2, sort_keys=True)
    tmp.replace(path)


def validate_translation(original: str, translated: str) -> bool:
    if not translated or not translated.strip():
        return False
    if not is_cyrillic(translated):
        return False
    if len(translated) > len(original) * MAX_TRANSLATION_RATIO + 15:
        return False
    return True


def fetch_exercises() -> list[dict]:
    logger.info("Загрузка %s", EXERCISES_JSON_URL)
    with urlopen(EXERCISES_JSON_URL, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    exercises = data if isinstance(data, list) else data.get("exercises", data)
    logger.info("Получено упражнений: %d", len(exercises))
    return exercises


# ─── Перевод через глоссарий ────────────────────────────────────────────────

def _normalize_for_glossary(name: str) -> str:
    return name.lower().strip().rstrip(".,;:")


def translate_by_glossary(english_name: str) -> str | None:
    """Перевод через глоссарий. Возвращает None, если не удалось."""
    if not english_name:
        return None

    raw = _normalize_for_glossary(english_name)

    # 1. Exact match
    if raw in GLOSSARY:
        return GLOSSARY[raw].capitalize()

    # 2. Самая длинная фраза-подстрока
    sorted_keys = sorted(GLOSSARY.keys(), key=len, reverse=True)
    for key in sorted_keys:
        if len(key) >= 5 and key in raw:
            remaining = raw.replace(key, "").strip()
            if not remaining:
                return GLOSSARY[key].capitalize()
            # остались только числа/скобки → ок
            if not _CYRILLIC_RE.search(remaining) and not _re.search(r"[a-zA-Z]", remaining):
                return GLOSSARY[key].capitalize()

    # 3. Word-by-word
    words = _re.findall(r"[a-zA-Zа-яА-Я]+", raw)
    if not words:
        return None
    translated = []
    unknown = []
    for w in words:
        if w in GLOSSARY:
            translated.append(GLOSSARY[w])
        elif w in {"and", "with", "to", "for", "the", "of", "a", "an"}:
            continue
        else:
            unknown.append(w)

    # >50% неизвестных или частичный перевод → отдаём LLM
    if len(unknown) > len(words) * 0.5:
        return None
    if unknown:
        return None

    if translated:
        return " ".join(translated).capitalize()
    return None


def apply_known_bad_fixes(translation: str) -> str:
    """Пост-фикс: заменяет известные плохие переводы 3B."""
    if not translation:
        return translation
    result = translation
    for bad, good in KNOWN_BAD_TRANSLATIONS.items():
        if bad in result.lower():
            result = _re.sub(_re.escape(bad), good, result, flags=_re.IGNORECASE)
    return result


# ─── LLM-fallback ────────────────────────────────────────────────────────────

TRANSLATION_PROMPT_TEMPLATE = """Ты переводчик фитнес-терминологии EN → RU.
Переведи названия упражнений на русский так, как их называют в зале.

ИСПОЛЬЗУЙ ЭТИ СООТВЕТСТВИЯ (обязательно!):
- Bench Press → Жим лёжа
- Dumbbell Bench Press → Жим гантелей лёжа
- Barbell Bench Press → Жим штанги лёжа
- Incline Bench Press → Жим на наклонной скамье
- Overhead Press → Жим над головой
- Shoulder Press → Жим на плечи
- Leg Press → Жим ногами
- Squat → Приседания
- Barbell Squat → Приседания со штангой
- Front Squat → Фронтальные приседания
- Goblet Squat → Кубковые приседания
- Hack Squat → Приседания в гаке
- Bulgarian Split Squat → Болгарские выпады
- Lunge → Выпад
- Deadlift → Становая тяга
- Romanian Deadlift → Румынская тяга
- Sumo Deadlift → Становая тяга сумо
- Bent Over Row → Тяга в наклоне
- Barbell Row → Тяга штанги в наклоне
- Dumbbell Row → Тяга гантели в наклоне
- Seated Row → Горизонтальная тяга
- T-Bar Row → Тяга Т-грифа
- Face Pull → Тяга к лицу
- Pull-Up → Подтягивания
- Chin-Up → Подтягивания обратным хватом
- Lat Pulldown → Вертикальная тяга
- Pulldown → Вертикальная тяга
- Pullover → Пуловер
- Push-Up → Отжимания от пола
- Dip → Отжимания на брусьях
- Bicep Curl → Сгибание на бицепс
- Hammer Curl → Сгибание молот
- Preacher Curl → Сгибание на скамье скота
- Tricep Extension → Разгибание на трицепс
- Tricep Pushdown → Разгибание на трицепс на блоке
- French Press → Французский жим
- Skull Crusher → Французский жим
- Fly → Разводка
- Crossover → Бабочка в кроссовере
- Pec Deck → Бабочка в тренажёре
- Lateral Raise → Махи в стороны
- Front Raise → Подъём перед собой
- Rear Delt Raise → Махи на задний пучок
- Leg Extension → Разгибание голени
- Leg Curl → Сгибание голени
- Calf Raise → Подъём на носки
- Hip Thrust → Ягодичный мост
- Plank → Планка
- Crunch → Скручивания
- Sit-Up → Подъём корпуса
- Ab Roller → Ролик для пресса
- Ab Crunch Machine → Скручивания в тренажёре
- Russian Twist → Русский твист
- Hanging Leg Raise → Подъём ног в висе
- Leg Raise → Подъём ног
- Bicycle → Велосипед
- Adductor → Сведение ног
- Abductor → Разведение ног
- Shrug → Шраги
- Dumbbell → Гантелей
- Barbell → Штанги
- Kettlebell → Гиря
- Cable → На блоке
- Machine → В тренажёре
- Smith → В Смите
- Smith Machine → В Смите
- Body Only → Своим весом
- Seated → Сидя
- Standing → Стоя
- Lying → Лёжа
- Incline → На наклонной
- Decline → На обратной наклонной
- Alternate / Alternating → Попеременно
- Single-Arm → Одной рукой
- Single-Leg → Одной ногой
- Close Grip → Узким хватом
- Wide Grip → Широким хватом
- Reverse Grip → Обратным хватом
- Overhand → Прямым хватом
- Underhand → Обратным хватом
- Reverse → Обратный
- Bent Over → В наклоне
- Assisted → С поддержкой
- Weighted → С весом

ПРАВИЛА:
- Никаких «жерело», «жерло», «добавки», «полуседня» — это ошибки.
- Hammer = «молот» (как в «сгибание молот»), не «жерло».
- Adductor = «приводящие» / «сведение ног», не «добавки».
- Sit-Up = «подъём корпуса», не «жим живота».
- Сохрани числа (3/4, 90/90, 21s) как есть.
- Не переводи маркеры (I, II, III) — оставляй латиницей.

ПЕРЕВЕДИ (верни translations с тем же id):

{items}
"""


def translate_batch(items: list[tuple[int, str]]) -> dict[int, str]:
    if not items:
        return {}

    lines = "\n".join(f'{i} | "{name}"' for i, name in items)
    prompt = TRANSLATION_PROMPT_TEMPLATE.format(items=lines)

    try:
        result: TranslationBatch = structured_chat(
            prompt=prompt,
            model_cls=TranslationBatch,
            model=settings.main_model,
            options=TRANSLATION_OPTIONS,
            max_attempts=2,
        )
    except Exception as e:
        logger.warning("translate_batch: LLM failed (%d items): %s", len(items), e)
        return {}

    out: dict[int, str] = {}
    by_id = dict(items)
    for t in result.translations:
        original = by_id.get(t.id)
        if original is None:
            continue
        ru = apply_known_bad_fixes(t.russian_name.strip())
        if validate_translation(original, ru):
            out[t.id] = ru
        else:
            logger.warning(
                "translate_batch: invalid id=%s '%s' → '%s'",
                t.id, original, ru,
            )
    return out


def translate_all(
    names: list[str],
    cache: dict[str, str],
    offline: bool,
) -> dict[str, str]:
    """
    Трёхэтапный перевод.
    Глоссарий имеет приоритет над кэшем — если в кэше плохой перевод,
    а в глоссарии правильный, глоссарий перезапишет.
    """
    # 1. Глоссарий (всегда перебивает кэш)
    by_glossary = 0
    for n in names:
        ru = translate_by_glossary(n)
        if ru and validate_translation(n, ru):
            if cache.get(n) != ru:
                cache[n] = ru
                by_glossary += 1
    if by_glossary:
        save_cache(CACHE_FILE, cache)
        logger.info("Глоссарий: %d названий переведено/исправлено", by_glossary)

    # 2. Оставшиеся — в LLM
    to_translate = [n for n in names if n not in cache]

    if not to_translate:
        logger.info("Все названия в кэше/глоссарии (%d), LLM не нужен", len(cache))
        return cache

    if offline:
        logger.info("Offline-режим: %d названий без перевода", len(to_translate))
        return cache

    logger.info(
        "LLM-перевод: %d названий (глоссарий не справился)", len(to_translate),
    )

    total_batches = (len(to_translate) + BATCH_SIZE - 1) // BATCH_SIZE
    for i in range(0, len(to_translate), BATCH_SIZE):
        batch_names = to_translate[i:i + BATCH_SIZE]
        batch_items = list(enumerate(batch_names))
        batch_num = i // BATCH_SIZE + 1
        logger.info(
            "Батч %d/%d: %d названий", batch_num, total_batches, len(batch_items),
        )

        result = translate_batch(batch_items)
        if result:
            for idx, ru in result.items():
                cache[batch_names[idx]] = ru
            save_cache(CACHE_FILE, cache)
            logger.info("  переведено: %d/%d", len(result), len(batch_items))
        else:
            logger.warning("  батч %d провалился", batch_num)

        time.sleep(BATCH_SLEEP_SEC)

    return cache


# ─── Преобразование в kwargs для Exercise ────────────────────────────────────

def map_exercise(ex: dict, russian_name: str | None) -> dict:
    equipment_raw = ex.get("equipment") or ""
    equipment = [e.strip().lower() for e in equipment_raw.split(",") if e.strip()]

    primary = [m.strip().lower() for m in (ex.get("primaryMuscles") or [])]
    secondary = [m.strip().lower() for m in (ex.get("secondaryMuscles") or [])]

    original_name = (ex.get("name") or "").strip()
    final_name = russian_name or original_name

    context = {
        "source": "free-exercise-db",
        "license": "Unlicense",
        "original_id": ex.get("id"),
        "original_name_en": original_name,
        "translated": bool(russian_name),
        "force": ex.get("force"),
        "mechanic": ex.get("mechanic"),
        "category": ex.get("category"),
        "secondary_muscles": secondary,
        "images": ex.get("images") or [],
    }

    return {
        "name": final_name[:200],
        "description": " ".join(ex.get("instructions") or []) or None,
        "primary_muscles": primary,
        "equipment": equipment,
        "difficulty_level": LEVEL_MAP.get(ex.get("level", "intermediate"), "intermediate"),
        "movement_pattern": ex.get("mechanic"),
        "contraindications": [],
        "is_canonical": True,
        "variant_context": context,
    }


def create_media(db, exercise: Exercise, images: list[str], original_name: str) -> int:
    created = 0
    for i, img_path in enumerate(images or []):
        if not img_path:
            continue
        url = IMAGE_BASE_URL + img_path.lstrip("/")
        db.add(ExerciseMedia(
            exercise_id=exercise.id,
            media_type="image",
            url=url,
            poster_url=None,
            caption=original_name,
            is_primary=(i == 0),
        ))
        created += 1
    return created


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Seed from free-exercise-db")
    parser.add_argument("--limit", type=int, default=None,
                        help="Обработать только первые N упражнений")
    parser.add_argument("--no-translate", action="store_true",
                        help="Не переводить названия")
    parser.add_argument("--offline", action="store_true",
                        help="Только кэш, без вызова LLM")
    parser.add_argument("--reset-cache", action="store_true",
                        help="Сбросить кэш перед запуском")
    parser.add_argument("--verbose", action="store_true",
                        help="Подробные логи")
    args = parser.parse_args()

    # ФИКС: force=True гарантирует применение уровня, даже если logging
    # уже был настроен импортами (ollama/pydantic/tenacity).
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        force=True,
    )

    # Fallback: print → stdout → Tee-Object (если logging сломан)
    print(f"[seed] start: limit={args.limit} translate={not args.no_translate} "
          f"offline={args.offline} reset_cache={args.reset_cache} verbose={args.verbose}")
    logger.info("=== seed_from_free_exercise_db START ===")

    # 1. Кэш
    if args.reset_cache and CACHE_FILE.exists():
        CACHE_FILE.unlink()
        print(f"[seed] cache reset: {CACHE_FILE}")
        logger.info("Кэш сброшен")
    cache: dict[str, str] = load_cache(CACHE_FILE)
    print(f"[seed] cache loaded: {len(cache)} entries")
    logger.info("Кэш загружен: %d записей", len(cache))

    # 2. Скачивание
    print(f"[seed] fetching {EXERCISES_JSON_URL}...")
    try:
        raw_exercises = fetch_exercises()
    except Exception as e:
        print(f"[seed] ERROR: fetch failed: {e}", file=sys.stderr)
        logger.error("Не удалось скачать exercises.json: %s", e)
        sys.exit(1)
    print(f"[seed] fetched {len(raw_exercises)} exercises")

    if args.limit:
        raw_exercises = raw_exercises[:args.limit]
        print(f"[seed] limited to first {args.limit}")
        logger.info("Ограничение: только первые %d", args.limit)

    # 3. Перевод
    all_names = [ex.get("name", "").strip() for ex in raw_exercises if ex.get("name")]
    if not args.no_translate:
        cache = translate_all(all_names, cache, offline=args.offline)
    else:
        print("[seed] translation disabled (--no-translate)")
        logger.info("Перевод отключён (--no-translate)")
    print(f"[seed] translations ready: {len(cache)} entries")

    # 4. Импорт
    print("[seed] connecting to DB...")
    db = SessionLocal()
    try:
        created_exercises = 0
        updated_existing = 0
        skipped = 0
        created_media = 0
        untranslated = 0

        for idx, ex in enumerate(raw_exercises, start=1):
            name_en = (ex.get("name") or "").strip()
            if not name_en:
                continue

            russian_name = cache.get(name_en)
            if russian_name is None:
                untranslated += 1

            payload = map_exercise(ex, russian_name)

            existing = (
                db.query(Exercise)
                .filter(or_(
                    Exercise.variant_context["original_name_en"].astext == name_en,
                    Exercise.name.ilike(name_en),
                ))
                .first()
            )

            if existing:
                # Миграция: обновить английское имя → русское
                if (
                    russian_name
                    and not is_cyrillic(existing.name)
                    and is_cyrillic(russian_name)
                ):
                    ctx = dict(existing.variant_context or {})
                    ctx["original_name_en"] = name_en
                    ctx["translated"] = True
                    existing.variant_context = ctx
                    existing.name = russian_name[:200]
                    updated_existing += 1
                    print(f"[seed] ~ {russian_name}  (was: {name_en})")
                    logger.info("  обновлено: '%s' → '%s'", name_en, russian_name)
                else:
                    skipped += 1
                continue

            exercise = Exercise(**payload)
            db.add(exercise)
            db.flush()

            media_count = create_media(
                db, exercise, ex.get("images") or [], name_en,
            )
            created_media += media_count
            created_exercises += 1
            print(f"[seed] + {exercise.name}  (from: {name_en}) [media={media_count}]")

            if created_exercises % 25 == 0:
                db.commit()
                print(
                    f"[seed] commit: created={created_exercises} "
                    f"updated={updated_existing} skipped={skipped} "
                    f"media={created_media}",
                )
                logger.info(
                    "Прогресс: создано=%d, обновлено=%d, медиа=%d, пропущено=%d",
                    created_exercises, updated_existing, created_media, skipped,
                )

        db.commit()
        print(
            f"[seed] DONE: created={created_exercises} updated={updated_existing} "
            f"media={created_media} skipped={skipped} untranslated={untranslated}",
        )
        logger.info(
            "Готово. Создано: %d, обновлено: %d, медиа: %d, пропущено: %d, "
            "без перевода: %d",
            created_exercises, updated_existing, created_media,
            skipped, untranslated,
        )
    except Exception:
        db.rollback()
        logger.exception("Ошибка импорта")
        import traceback
        traceback.print_exc()
        print("[seed] FAILED — see traceback above", file=sys.stderr)
        sys.exit(1)
    finally:
        db.close()

    print("[seed] exit 0")
    logger.info("=== seed_from_free_exercise_db END ===")


# ─── Точка входа ──────────────────────────────────────────────────────────────
# ФИКС: без этого блока main() НЕ ВЫЗЫВАЕТСЯ — скрипт молча завершается
# с exit code 0 и без вывода. Это была причина пустого seed_test.log.

if __name__ == "__main__":
    main()