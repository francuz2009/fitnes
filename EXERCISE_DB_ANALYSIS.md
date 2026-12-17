# Анализ баз упражнений и импорт в приложение

Документ отвечает на вопрос: **какие открытые базы упражнений доступны в декабре 2026,
чем они различаются по требованиям к приложению (группы мышц, уровень сложности,
русское название и пояснение, актуальность) и что именно внедрено в проект.**

Связанный код: [`import_exercise_dataset.py`](import_exercise_dataset.py) в каталоге `backend/`.

---

## 1. Что уже есть в проекте

Каталог наполнен из **free-exercise-db**: 885 записей + 17 AI-записей + 5 ручных.
Проблемы текущей схемы, которые видны на живых данных:

| Требование | Состояние в БД | Вывод |
|---|---|---|
| Разделение на группы мышц | `primary_muscles` = плоский массив сырых значений (`quadriceps`, `lats`, `middle back`, `abdominals`) | Фильтры по «группе» приходится строить из синонимов (`retrieval.py`, `rule_engine.py`); единого словаря нет |
| Уровень сложности | `difficulty_level` заполнен у 100% (beginner/intermediate/advanced), **но не выведен в API** | Тренер и LLM не видят уровень; фильтра по сложности нет |
| Русское название | 904 из 907 записей (по `translations_cache.json` + LLM) | В целом закрыто |
| Русское пояснение | `description` = английские `instructions` free-exercise-db; русские тексты в БД не хранятся | **Главный пробел** |
| Актуальность | free-exercise-db — архивный датасет (разархивированный из `wrkout/exercises.json`, стиль ~2012 г.), но **активно обновляется**: последние коммиты 14.12.2026, CI-линт схемы, релизы с pinned артефактами | Жив, но не «свежий %». Современных движений (например, suspension straps, landmine) в нём почти нет |

> Названия хранятся в `name`, английский оригинал — в `variant_context.original_name_en`,
> медиа — в `exercise_media` (1 746 файлов).

---

## 2. Сравнение источников (проверено 15.12.2026)

| Источник | Упражнений | Группы мышц | Уровень сложности | Русский | Лицензия | Актуальность |
|---|---|---|---|---|---|---|
| **[yuhonas/free-exercise-db](https://github.com/yuhonas/free-exercise-db)** | 876–887 (в проекте 885) | 17 фиксированных мышц (`primaryMuscles`/`secondaryMuscles`), без иерархии групп | ✔ `level`: beginner/intermediate/expert | ✘ английский | **Unlicense** (данные; картинки — провенанс под вопросом, см. README) | Активен: коммиты 12–14.12.2026, CI-линт, релизы v*. Архивная база ~2012 г. |
| **[wger](https://wger.de/api/v2/)** (wger-project) | 986 на 15.12.2026 (было 966 летом) | ✔ категории (Abs/Arms/Back/Calves/Cardio/Chest/Legs/Shoulders) + мышцы (39 анатомических) | ✘ **нет поля difficulty** | ✔ 33 языка, **русский есть (id=5)**, но покрытие частичное (у части упражнений только английский) | Код AGPL; данные — **per-entry CC** (встречаются CC-BY-SA 4.0) | Активен, релиз **2.7** (03.09.2026); API официально поддерживается, OpenAPI-спека |
| **[hasaneyldrm/exercises-dataset](https://github.com/hasaneyldrm/exercises-dataset)** | 1324 | ✔ `body_part` (10 частей) + `target` + `muscle_group` + `secondary_muscles` | ✘ нет | ✔ **русские `instruction_steps.ru`** (машинный перевод, вычитан програмmatically) | Данные/тексты **MIT**; **медиа — © Gym visual**, репозиторий не даёт прав | Последний коммит **июль 2026**; данные статичны, но 1324 упражнения — самый большой набор с RU |
| **[MoveKit exercise-database](https://github.com/movekit-dev/exercise-database)** | 697 | ✔ 16 групп мышц (Chest/Back/Quadriceps/…) + secondary | ✔ `difficulty`: beginner 409 / intermediate 239 / advanced 49 | ✘ 13 языков, **русского нет** | **CC BY 4.0** (метаданные), нужно указание авторства; 3D-видео — коммерческие | Активен: релизы v1.0.20261206 и v1.0.20261210 |
| **[ExerciseDB / AscendAPI](https://aifitnessapi.com/compare/exercisedb-vs-free-exercise-db)** | 1500 (V1, бесплатно без ключа) / 11 000+ (V2) | ✔ `bodyParts`, `targetMuscles` | ✘ | ✘ | Проприетарные Terms; зеркала на GitHub рискуют DMCA | Живой сервис, но подписка/V2 платный |
| **RepDB** ([HuggingFace](https://huggingface.co/blog/RepDB/free-exercise-dataset-with-images)) | 708 | ✔ muscles | ✔ difficulty | ✘ (EN/DE/ES) | Free для приложений **с обязательным credit**, запрещена перепубликация как датасета/API | Ноябрь 2026, статичный релиз |
| **ChineFit/国内 датасеты** | — | — | — | — | нет явной лицензии | нерелевантно |

### Ключевые выводы

1. **Ни одна открытая база не закрывает все четыре требования сразу.**
   Группы мышц + уровень + RU-названия + RU-пояснения есть только в комбинации 2–3 источников.
2. **wger** — единственный, где русский язык является **официальным языком данных**
   (API `language=5`), но у него нет уровня сложности и лицензия данных per-entry
   (частично CC-BY-SA → требует атрибуции и ShareAlike при рераспространении датасета;
   в закрытом продукте допустимо, но надо фиксировать лицензию каждой записи).
3. **free-exercise-db** остаётся каноном групп мышц и уровней, но требует перевода пояснений.
4. **hasaneyldrm/exercises-dataset** — самый быстрый способ получить русские пошаговые
   инструкции к 1324 упражнениям (MIT), но уровень сложности придётся выводить
   из другого источника.
5. **MoveKit** — единственный бесплатный и юридически чистый источник **уровня сложности
   + паттерна движения + MET** для современных движений и кроссуолк по ID ExerciseDB.
6. Медиа: **используем только free-exercise-db** (два JPG на упражнение, Unlicense).
   Медиа hasaneyldrm (GIF 180×180 © Gym visual) и MoveKit (watermarked 3D MP4)
   в приложение не импортируются — скрипт их не скачивает.

### Рекомендуемая стратегия (реализована в скрипте)

| Поле | Источник (приоритет) |
|---|---|
| `primary_muscles` / группы | free-exercise-db → exercises-dataset (`target`) → маппинг MoveKit (`targetToPrimaryMuscle`) |
| Уровень сложности | существующее значение в БД → free-exercise-db `level` → MoveKit `difficulty` (через crosswalk по ID ExerciseDB) |
| Русское название | БД (если уже русское) → `translations_cache.json` → глоссарий проекта; LLM — отдельным шагом |
| Русское пояснение | exercises-dataset `instructions.ru` (сохраняется в `description`), оригинал — в `variant_context.instructions_en` |
| Оборудование | free-exercise-db `equipment` → exercises-dataset (нормализуется к словарю БД: `body only`, `e-z curl bar`, `kettlebells`) |
| Медиа | только free-exercise-db JPG (существующий механизм `exercise_media`) |

---

## 3. Что делает `backend/import_exercise_dataset.py`

Скрипт **идемпотентный** (повторный запуск ничего не дублирует) и по умолчанию работает
неразрушающе: существующие проверенные поля (мышцы, оборудование, уровень) не перезаписывает.

1. Загружает четыре JSON (в кэш `backend/.cache/exercise_import/`), поддерживает `--refresh`,
   `--sources-dir` для офлайн-режима. В отчёте фиксируется `sha256` каждого источника —
   воспроизводимость как у `prompt_hash`.
2. Сопоставляет упражнения: нормализованное название (EN) ↔ free-exercise-db,
   ID ExerciseDB ↔ MoveKit через `crosswalk-exercisedb.json`.
3. Для существующих записей БД: заполняет `description` русским текстом (сохраняя
   `description_en` в `variant_context`), переименовывает английские имена в русские,
   обогащает `variant_context` (provenance: id/лицензия/дата каждого источника,
   `difficulty_source`, `instructions_ru_steps`).
4. Новые записи создаёт **только** при наличии русского имени и подтверждённого уровня
   (флаги `--allow-untranslated`, `--allow-unknown-difficulty` ослабляют правило для аналитики).
5. Пишет JSON-отчёт со статистикой и пропусками + ошибки отдельных записей не роняют импорт
   (батч-коммиты, rollback на запись).

### Запуск

```powershell
# из каталога backend (уже активирован venv)
python import_exercise_dataset.py --dry-run              # только отчёт
python import_exercise_dataset.py --limit 50 --verbose   # пробный прогон
python import_exercise_dataset.py                        # боевой импорт
python import_exercise_dataset.py --allow-untranslated --dry-run   # оценка покрытия
```

### Результаты первого dry-run (15.12.2026, реальные данные)

| Режим | обновлено | создано | пропущено | причина |
|---|---|---|---|---|
| строгий (по умолчанию) | 133 | 6 | 1185 | `no_russian_name=1154`, `no_difficulty=31` |
| `--allow-untranslated --allow-unknown-difficulty` | 133 | 1184 | 7 | дубликаты названий внутри источника |

Из 133 распознанных записей по упражнениям Level докидывается не нужен — у 100% уже есть
`difficulty_level`; из 6 новых записей у всех уровень пришёл из MoveKit. Покрытие
**уровня сложности** для новых упражнений: 291 из 1184 (24,6%: MoveKit совпадения),
остальные без уровня — это принципиальное ограничение открытых источников, а не ошибка импорта.

Слабые места, которые стоит закрыть отдельным этапом:
- **Имена**: из 1184 новых записей только 38 переводятся глоссарием — остальные нуждаются
  в LLM-переводе (скрипт уже поддерживает `translations_cache.json`; логику вызова LLM можно
  перенести из `seed_from_free_exercise_db.py`, но это отдельный прогон, требующий Ollama).
- **Уровень сложности**: для 76% ExerciseDB-упражнений его нет ни в одном бесплатном
  источнике. Варианты: (а) вывести эвристически из `mechanic`/`equipment`/`force`
  (риск ложных меток), (б) запросить у тренеров в UI (например, редактор упражнения),
  (в) оставить `NULL` и показывать «не указан» — **выбран текущий вариант (в)**.

---

## 4. Схема: что рекомендуется добавить в БД

Сейчас группы мышц — плоский `TEXT[]`. Для фильтров и UI библиотеки предлагается
**не менять существующие таблицы**, а добавить справочники поверх:

```sql
CREATE TABLE muscle_groups (
    id          serial PRIMARY KEY,
    code        text UNIQUE NOT NULL,      -- 'chest', 'legs', ...
    name_ru     text NOT NULL,             -- 'Грудь'
    name_en     text NOT NULL
);
CREATE TABLE muscle_group_members (
    group_id    integer REFERENCES muscle_groups(id),
    muscle      text NOT NULL,             -- 'pectorals', 'quadriceps'
    PRIMARY KEY (group_id, muscle)
);
```

`retrieval.py` и `rule_engine.py` уже содержат синонимы (`FOCUS_SYNONYMS`, `FOCUS_MUSCLE_MAP`) —
их можно заменить этими справочниками без изменения логики. Уровень сложности уже лежит
в `exercises.difficulty_level`; отдельная миграция не нужна, нужен только фильтр в API
(`GET /api/exercises?level=beginner`).

---

## 5. Лицензионные обязательства при использовании

| Источник | Обязательство |
|---|---|
| free-exercise-db | данные — Unlicense (без обязательств). Для картинок провенанс не подтверждён автором (см. issue #13) — не блокирует, но фиксируется в `variant_context.sources` |
| exercises-dataset | MIT: сохранять copyright notice; **медиа не использовать** без договора с Gym visual |
| MoveKit | CC BY 4.0: указывать «Exercise data by MoveKit (https://movekit.com), CC BY 4.0» в README/кредах продукта |
| wger | per-entry CC (частично CC-BY-SA): фиксировать лицензию каждой записи; при выборе wger — реализовать `--source wger` (API `/api/v2/exerciseinfo/?language=5`, пагинация 20/100, рейт-лимит на создание упражнений 20/час) |

Скрипт уже пишет провенанс каждой записи (`variant_context.sources[].license`),
поэтому на этапе юридической проверки можно выгрузить, откуда взято каждое упражнение.
