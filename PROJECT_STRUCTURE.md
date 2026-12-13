# 🏋️ Fitness AI Platform: Структура проекта и Архитектура

## 🎯 Главная идея проекта

**ИИ предлагает → БД ограничивает → тренер утверждает → веса накапливаются.**

Четыре сигнала, отделяющие «LLM выдал что-то» от продукта:

1. `change_percentage` < 30% — доля правок тренера (в `plan_diff.py`).
2. `retrieved_exercise_ids` + `prompt_hash` + `prompt_version` — воспроизводимость генерации.
3. `ExerciseVariantWeight` с `client:<id>` — Flywheel: система учится на approve.
4. `ClientPerformanceLog` — автоподстановка рабочих весов.

## 📁 Общая структура репозитория

```text
fitnes/
├── backend/                       # Python FastAPI бэкенд
│   ├── app/
│   ├── alembic/
│   ├── alembic.ini
│   ├── .env
│   ├── setup_db.py                # Только для локальной dev-среды (НЕ для миграций)
│   ├── seed_exercises_advanced.py
│   ├── create_admin.py
│   └── recalculate_diff.py
├── frontend/                      # React (Vite + TypeScript)
│   ├── src/
│   │   ├── api/
│   │   ├── pages/
│   │   └── App.tsx
│   └── package.json
└── PROJECT_STRUCTURE.md
```

## 📁 Backend — структура

```text
app/
├── main.py                        # FastAPI, CORS, подключение роутеров
├── database.py                    # SQLAlchemy Engine, get_db, get_db_session
├── models.py                      # ORM модели (9 таблиц, см. раздел «База данных»)
├── auth.py                        # JWT, хэширование, get_current_user
│
├── core/
│   └── config.py                  # Settings: db_*, secret_key, main_model,
│                                  # fast_model, plan_num_ctx=4096,
│                                  # plan_num_predict=1500, llm_provider
│
├── services/                      # БИЗНЕС-ЛОГИКА
│   ├── agent/
│   │   ├── prompts.py             # PROMPT_VERSION, EXTRACTION_PROMPT_VERSION,
│   │   │                          # PLAN_SYSTEM_PROMPT, FEW_SHOT_EXAMPLE,
│   │   │                          # build_plan_prompt (previous_comments),
│   │   │                          # build_workout_prompt, build_extraction_prompt,
│   │   │                          # _linearize_exercises
│   │   ├── llm_client.py          # structured_chat(prompt, model_cls, ...)
│   │   │                          # constrained decoding через format=JSON Schema,
│   │   │                          # tenacity-ретраи, _flatten_schema для $ref,
│   │   │                          # PLAN_OPTIONS и EXTRACTION_OPTIONS
│   │   └── parse_notes.py         # extract_limitations_from_text → list[str]
│   │
│   ├── retrieval.py               # get_best_exercises_for_client(client, db, focus=None)
│   │                              # → (allowed, retrieved_ids)
│   │                              # 3 контекста: level:, limitation:, client: (×0.5)
│   │
│   ├── rule_engine.py             # run_rule_engine, run_workout_rule_engine
│   │                              # дни, противопоказания (fuzzy), дубли,
│   │                              # риск перетренированности
│   │
│   ├── weight_updater.py          # on_plan_approved (kept/added +1.0, replaced -0.5),
│   │                              # update_weight_for_client, on_client_negative_feedback
│   │                              # _bump_weight: clamp at 0, не коммитит
│   │
│   ├── plan_diff.py               # compute_diff → change_percentage (KPI < 30%)
│   │
│   ├── audit_service.py           # finalize_plan_audit → approved_data + diff_stats
│   │
│   ├── profile_service.py         # Асинхронное извлечение ограничений из free_text
│   │
│   ├── performance_service.py     # get_last_performance, get_last_performances_batch,
│   │                              # save_performance(..., commit=False)
│   │
│   ├── comment_service.py         # create_comment, get_plan_comments,
│   │                              # get_recent_client_comments_for_prompt
│   │                              # (ТЗ 3.5: комментарии в контекст следующей генерации)
│   │
│   ├── plan_edit_service.py       # Атомарное редактирование:
│   │                              # update_exercise, delete_exercise,
│   │                              # replace_exercise, add_exercise
│   │                              # Только для status in ('draft_ai', 'edited')
│   │
│   ├── plan_version_service.py    # Append-only история (ТЗ 3.4):
│   │                              # snapshot(plan, ..., change_source, ...),
│   │                              # list_versions, get_version_detail,
│   │                              # revert_to → новая версия, не удаление
│   │
│   ├── plan_service.py            # generate_plan_task (week):
│   │                              #   Retrieval → batch веса → LLM (structured) →
│   │                              #   Rule Engine → save + snapshot('generated')
│   │                              # generate_single_plan_task (single):
│   │                              #   generate_single_workout → _single_to_weekly →
│   │                              #   save + snapshot('generated')
│   │                              # generate_month_plan_task (month, 4 недели):
│   │                              #   цикл по 4 неделям с offset week_start_date
│   │                              # + in-memory generation_tasks с TTL=5 мин
│   │                              # + cleanup_old_tasks
│   │                              # Все три принимают initiated_by_user_id
│   │
│   └── workout_builder_service.py # generate_single_workout → (draft, metadata)
│                                  # metadata: prompt_hash, prompt_version,
│                                  # retrieved_ids, model, warnings
│
├── routers/                       # HTTP-логика (валидация, проверка прав)
│   ├── auth.py                    # POST /api/auth/register, /api/auth/login
│   ├── users.py                   # GET/PUT /api/users/profile
│   │                              # PUT очищает additional_sport_* при sport=null
│   ├── exercises.py               # GET/POST /api/exercises
│   ├── trainers.py                # GET /api/trainer/clients,
│   │                              # GET /api/trainer/clients/{id}/plans
│   ├── admins.py                  # управление клиентами (reassign, delete)
│   ├── plans.py                   # Генерация:
│   │                              #   POST /generate (single|week|month)
│   │                              #   POST /generate_draft (legacy week)
│   │                              #   GET /tasks/{id}
│   │                              # Чтение и approve:
│   │                              #   GET /{id} (client видит только approved)
│   │                              #   PUT /{id} (bulk, snapshot 'edited')
│   │                              #   POST /{id}/approve (snapshot 'approved')
│   │                              #   GET /{id}/audit-log (с initiated_by_name)
│   │                              # Атомарное редактирование:
│   │                              #   PATCH /{id}/days/{d}/exercises/{e}
│   │                              #   DELETE /{id}/days/{d}/exercises/{e}
│   │                              #   POST /{id}/days/{d}/exercises/{e}/replace
│   │                              #   POST /{id}/days/{d}/exercises
│   │                              # Комментарии (ТЗ 3.5):
│   │                              #   POST /{id}/comments
│   │                              #   GET /{id}/comments
│   │                              # История версий (ТЗ 3.4):
│   │                              #   GET /{id}/versions
│   │                              #   GET /{id}/versions/{version_id}
│   │                              #   POST /{id}/revert/{version_id}
│   ├── workouts.py                # POST /generate_single,
│   │                              # POST /sessions/{id}/approve
│   └── public.py                  # GET /api/trainers (публичный список)
│
└── schemas/                       # Pydantic-модели
    ├── __init__.py                # Barrel export
    ├── auth.py                    # UserRegister, UserLogin, TokenResponse
    ├── users.py                   # UserProfile, UserProfileUpdate (валидатор sport),
    │                              # ClientResponse, NotesInsight
    ├── exercises.py               # ExerciseCreate, ExerciseResponse
    ├── plans.py                   # Базовые: WeeklyPlanDraft, TrainingDay,
    │                              #   PlannedExercise, SingleWorkoutDraft,
    │                              #   SingleWorkoutRequest, WorkoutPlan,
    │                              #   WorkoutTemplate*
    │                              # Периоды: PlanPeriod, GeneratePlanRequest
    │                              # Редактирование: ExerciseUpdateRequest,
    │                              #   ExerciseReplaceRequest, ExerciseAddRequest
    │                              # Комментарии: PlanCommentCreate, PlanCommentResponse
    │                              # Версии: PlanVersionSummary, PlanVersionDetail,
    │                              #   RevertResponse
    └── trainers.py                # AssignWorkoutRequest
```
