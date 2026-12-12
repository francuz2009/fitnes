# 🏋️ Fitness AI Platform: Структура проекта и Архитектура

Этот документ описывает структуру проекта, ключевые архитектурные решения и правила внесения изменений. Используйте его как справочник при разработке.

## 📁 Общая структура репозитория

```text
fitnes/
├── backend/                 # Python FastAPI бэкенд
│   ├── app/                 # Исходный код приложения
│   ├── alembic/             # Миграции базы данных
│   ├── alembic.ini          # Конфигурация Alembic
│   ├── .env                 # Переменные окружения (НЕ коммитить!)
│   ├── setup_db.py          # Скрипт инициализации БД (только для локальной dev-среды)
│   ├── seed_exercises_advanced.py # Скрипт наполнения БД упражнениями
│   ├── create_admin.py      # Скрипт создания администратора
│   └── recalculate_diff.py  # Скрипт пересчёта diff_stats для старых планов
├── frontend/                # React (Vite + TypeScript) фронтенд
│   ├── src/
│   │   ├── api/             # Клиент для запросов к API (axios), разделен на модули
│   │   ├── pages/           # Страницы приложения (Dashboard, Auth, PlanEditor)
│   │   └── App.tsx          # Настройка React Router и защита роутов
│   └── package.json
└── PROJECT_STRUCTURE.md     # ЭТОТ ФАЙЛ

## Структура Backend

app/
app/
├── main.py                  # Точка входа. Инициализация FastAPI, CORS и подключение роутеров.
├── database.py              # Настройка SQLAlchemy Engine и функции сессий (get_db, get_db_session).
├── models.py                # SQLAlchemy ORM модели (Таблицы БД).
│                            # Включает: User, Exercise, ExerciseVariantWeight, ExerciseMedia,
│                            # WeeklyPlan, PlanComment, PlanGenerationLog
├── auth.py                  # Логика аутентификации: хэширование паролей, JWT, зависимость get_current_user.
├── llm.py                   # Тонкий фасад для обратной совместимости (реальная логика в services/).
│
├── core/                    # Централизованная конфигурация
│   └── config.py            # Настройки БД, LLM и Auth через Pydantic Settings (читает .env)
│                            # Содержит: database_url, secret_key, main_model, fast_model,
│                            # plan_num_ctx, plan_num_predict, llm_provider
│
├── services/                # Бизнес-логика (вынесена из монолитного llm.py)
│   ├── agent/
│   │   ├── prompts.py       # Промпты для LLM (версионируемые)
│   │   │                    # PLAN_SYSTEM_PROMPT, build_plan_prompt(), LIMITATIONS_EXTRACTION_PROMPT
│   │   ├── llm_client.py    # Единая точка вызова Ollama с гарантией JSON-ответа
│   │   │                    # structured_chat() - автоматическая очистка от markdown, парсинг JSON
│   │   └── parse_notes.py   # Извлечение ограничений из свободного текста клиента
│   │                        # extract_limitations_from_text() - использует fast_model (1.5B)
│   │
│   ├── retrieval.py         # Выбор лучших вариантов упражнений
│   │                        # get_best_exercises_for_client() - возвращает (exercises, retrieved_ids)
│   │                        # Учитывает 3 контекста: level:<fitness_level>, limitation:<limit>,
│   │                        # client:<id> (персональный контекст с весом 0.5)
│   │
│   ├── rule_engine.py       # Жесткая валидация черновика плана (безопасность)
│   │                        # run_rule_engine() - проверяет:
│   │                        # 1. Соответствие числа дней weekly_sessions
│   │                        # 2. Противопоказания (двойная защита после retrieval)
│   │                        # 3. Перетренированность при высоком доп. спорте
│   │
│   ├── weight_updater.py    # Обновление контекстных весов при утверждении (Flywheel)
│   │                        # on_plan_approved() - инкрементирует веса для client:<id>
│   │                        # on_client_negative_feedback() - декрементирует при жалобах
│   │                        # Использует set() для дедупликации упражнений в плане
│   │
│   ├── plan_diff.py         # Вычисление разницы между черновиком ИИ и итоговой версией
│   │                        # compute_plan_diff() - возвращает статистику:
│   │                        # - total_exercises_in_draft/approved
│   │                        # - exercises_modified/added/removed
│   │                        # - change_percentage (ключевая метрика MVP: < 30%)
│   │                        # - modifications_details (детальные изменения)
│   │
│   ├── audit_service.py     # Сервис аудита генераций
│   │                        # finalize_plan_audit() - вызывается при утверждении плана
│   │                        # Вычисляет diff и сохраняет в plan_generation_logs
│   │
│   ├── profile_service.py   # Асинхронная обработка профиля клиента
│   │                        # extract_limitations_task() - фоновая задача извлечения ограничений
│   │                        # Запускается через BackgroundTasks, не блокирует API
│   │
│   └── plan_service.py      # Оркестратор генерации плана
│                            # generate_plan_task() - полный цикл:
│                            # Retrieval → LLM Call → Rule Engine → Save to DB → Create Audit Log
│                            # generation_tasks - in-memory dict с TTL (5 минут)
│                            # cleanup_old_tasks() - удаляет старые задачи
│
├── routers/                 # API эндпоинты (только HTTP-логика, без бизнес-логики)
│   ├── __init__.py
│   ├── auth.py              # POST /api/auth/register, POST /api/auth/login
│   ├── users.py             # PUT /api/users/profile (асинхронное обновление)
│   │                        # GET /api/users/profile
│   ├── exercises.py         # GET /api/exercises, POST /api/exercises
│   ├── trainers.py          # GET /api/trainer/clients
│   │                        # GET /api/trainer/clients/{client_id}/plans
│   │                        # POST /api/trainer/plans/{id}/approve (с flywheel + audit)
│   ├── admins.py            # GET /api/admin/clients
│   │                        # PUT /api/admin/clients/{id}/reassign
│   │                        # DELETE /api/admin/clients/{id}
│   ├── plans.py             # POST /api/plans/generate_draft (асинхронная генерация)
│   │                        # GET /api/plans/tasks/{task_id} (проверка статуса с TTL)
│   │                        # GET /api/plans/{id} (получение плана)
│   │                        # PUT /api/plans/{id} (редактирование тренером)
│   │                        # POST /api/plans/{id}/approve (утверждение + flywheel + audit)
│   │                        # GET /api/plans/{id}/audit-log (аудит генераций)
│   └── public.py            # GET /api/trainers (публичный список для регистрации)
│
└── schemas/                 # Pydantic модели для валидации запросов/ответов
    ├── __init__.py          # Экспорт всех схем для удобного импорта
    ├── auth.py              # UserRegister, UserLogin, TokenResponse
    ├── users.py             # UserProfile, UserProfileUpdate, ClientResponse
    ├── exercises.py         # ExerciseCreate, ExerciseResponse
    ├── plans.py             # WeeklyPlanDraft, TrainingDay, PlannedExercise
    │                        # WorkoutTemplateCreate, WorkoutTemplateResponse
    └── trainers.py          # AssignWorkoutRequest

```

# Запуск сервера

python -m uvicorn app.main:app --reload

# Создание миграции

alembic revision --autogenerate -m "description"

# Применение миграций

alembic upgrade head

# Откат последней миграции

alembic downgrade -1

# Пересчёт diff_stats для старых планов

python recalculate_diff.py

# Проверка структуры БД

psql -U fitness_user -d fitness_app -c "\dt"

# Установка зависимостей

npm install

# Запуск dev-сервера

npm run dev

# Сборка для продакшена

npm run build

# Проверка типов

npm run type-check
