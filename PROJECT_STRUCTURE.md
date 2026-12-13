# 🏋️ Fitness AI Platform: Структура проекта и Архитектура

Документ описывает текущее состояние проекта после выравнивания по ТЗ v1.1.
Используйте как справочник при разработке и код-ревью.

## 🎯 Главная идея проекта

**ИИ предлагает → БД ограничивает → тренер утверждает → веса накапливаются.**

Четыре сигнала, отделяющие «LLM выдал что-то» от продукта:

1. `change_percentage` < 30% — доля правок тренера (в `plan_diff.py`).
2. `retrieved_exercise_ids` + `prompt_hash` — воспроизводимость генерации.
3. `ExerciseVariantWeight` с `client:<id>` — Flywheel: система учится на approve.
4. `ClientPerformanceLog` — автоподстановка рабочих весов.

## 📁 Общая структура репозитория

```text
fitnes/
├── backend/                       # Python FastAPI бэкенд
│   ├── app/                       # Исходный код приложения
│   ├── alembic/                   # Миграции базы данных
│   ├── alembic.ini                # Конфигурация Alembic
│   ├── .env                       # Переменные окружения (НЕ коммитить!)
│   ├── setup_db.py                # Локальная инициализация БД (НЕ для миграций)
│   ├── seed_exercises_advanced.py # Наполнение БД упражнениями
│   ├── create_admin.py            # Создание администратора
│   └── recalculate_diff.py        # Пересчёт diff_stats для старых планов
├── frontend/                      # React (Vite + TypeScript)
│   ├── src/
│   │   ├── api/                   # axios-клиенты по модулям
│   │   ├── pages/                 # Dashboard, Auth, PlanEditor
│   │   └── App.tsx                # React Router + защита роутов
│   └── package.json
└── PROJECT_STRUCTURE.md           # ЭТОТ ФАЙЛ
```

# Backend — структура app/

```text
app/
├── main.py                        # FastAPI, CORS, подключение роутеров
├── database.py                    # SQLAlchemy Engine, get_db, get_db_session
├── models.py                      # ORM модели (8 таблиц)
├── auth.py                        # JWT, хэширование, get_current_user
│
├── core/
│   └── config.py                  # Settings (Pydantic, читает .env):
│                                  # db_*, secret_key, main_model, fast_model,
│                                  # plan_num_ctx=4096, plan_num_predict=1500
│
├── services/                      # БИЗНЕС-ЛОГИКА
│   ├── agent/
│   │   ├── prompts.py             # PROMPT_VERSION, EXTRACTION_PROMPT_VERSION,
│   │   │                          # PLAN_SYSTEM_PROMPT, FEW_SHOT_EXAMPLE,
│   │   │                          # build_plan_prompt, build_workout_prompt,
│   │   │                          # build_extraction_prompt, _linearize_exercises
│   │   ├── llm_client.py          # structured_chat(prompt, model_cls, ...) —
│   │   │                          # constrained decoding через format=JSON Schema,
│   │   │                          # tenacity-ретраи, _flatten_schema для $ref,
│   │   │                          # PLAN_OPTIONS и EXTRACTION_OPTIONS
│   │   └── parse_notes.py         # extract_limitations_from_text → list[str]
│   │                              # через LimitationsOutput (structured output)
│   │
│   ├── retrieval.py               # get_best_exercises_for_client(client, db, focus=None)
│   │                              # → (allowed: list[dict], retrieved_ids: list[int])
│   │                              # 3 контекста весов: level:, limitation:, client: (×0.5)
│   │
│   ├── rule_engine.py             # run_rule_engine, run_workout_rule_engine
│   │                              # Правила: дни, противопоказания (fuzzy), дубли,
│   │                              # риск перетренированности при высоком доп. спорте
│   │
│   ├── weight_updater.py          # on_plan_approved(plan_id, db) — инкремент client:<id>
│   │                              # update_weight_for_client(...) — НЕ коммитит,
│   │                              # caller отвечает за коммит
│   │
│   ├── plan_diff.py               # compute_diff → change_percentage (KPI < 30%)
│   │
│   ├── audit_service.py           # finalize_plan_audit(plan_id, db) — сохраняет
│   │                              # approved_data + diff_stats в PlanGenerationLog
│   │
│   ├── profile_service.py         # Асинхронное извлечение ограничений из free_text
│   │
│   ├── performance_service.py     # get_last_performance, get_last_performances_batch,
│   │                              # save_performance(..., commit=False)
│   │
│   ├── plan_service.py            # generate_plan_task — оркестратор недельного плана:
│   │                              # Retrieval → batch обогащение весами → LLM
│   │                              # (structured) → Rule Engine → save
│   │                              # + in-memory generation_tasks с TTL=5 мин
│   │                              # + cleanup_old_tasks()
│   │
│   └── workout_builder_service.py # generate_single_workout(...) → (draft, metadata)
│                                  # metadata: {prompt_hash, prompt_version,
│                                  # retrieved_ids, model, warnings}
│
├── routers/                       # HTTP-логика (валидация, проверка прав)
│   ├── auth.py                    # POST /api/auth/register, /api/auth/login
│   ├── users.py                   # GET/PUT /api/users/profile
│   ├── exercises.py               # GET/POST /api/exercises
│   ├── trainers.py                # GET /api/trainer/clients,
│   │                              # GET /api/trainer/clients/{id}/plans
│   ├── admins.py                  # управление клиентами (reassign, delete)
│   ├── plans.py                   # POST /generate_draft, GET /tasks/{id},
│   │                              # GET /{id}, PUT /{id}, POST /{id}/approve,
│   │                              # GET /{id}/audit-log
│   ├── workouts.py                # POST /generate_single, POST /sessions/{id}/approve
│   └── public.py                  # GET /api/trainers (публичный список)
│
└── schemas/                       # Pydantic-модели
    ├── __init__.py                # Barrel export
    ├── auth.py                    # UserRegister, UserLogin, TokenResponse
    ├── users.py                   # UserProfile, UserProfileUpdate, ClientResponse
    ├── exercises.py               # ExerciseCreate, ExerciseResponse
    ├── plans.py                   # WeeklyPlanDraft, TrainingDay, PlannedExercise,
    │                              # SingleWorkoutDraft, SingleWorkoutRequest,
    │                              # WorkoutPlan, WorkoutTemplate*
    └── trainers.py                # AssignWorkoutRequest
```
