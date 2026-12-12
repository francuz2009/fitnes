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
│   └── create_admin.py      # Скрипт создания администратора
├── frontend/                # React (Vite + TypeScript) фронтенд
│   ├── src/
│   │   ├── api/             # Клиент для запросов к API (axios), разделен на модули
│   │   ├── pages/           # Страницы приложения (Dashboard, Auth, PlanEditor)
│   │   └── App.tsx          # Настройка React Router и защита роутов
│   └── package.json
└── PROJECT_STRUCTURE.md     # ЭТОТ ФАЙЛ

## Структура Backend
app/
├── main.py                  # Точка входа. Инициализация FastAPI, CORS и подключение роутеров.
├── database.py              # Настройка SQLAlchemy Engine и функции сессий (get_db, get_db_session).
├── models.py                # SQLAlchemy ORM модели (Таблицы БД).
├── auth.py                  # Логика аутентификации: хэширование паролей, JWT, зависимость get_current_user.
├── llm.py                   # Тонкий фасад для обратной совместимости (реальная логика в services/).
│
├── core/                    # <-- НОВОЕ: Централизованная конфигурация
│   └── config.py            # Настройки БД, LLM и Auth через Pydantic Settings (читает .env)
│
├── services/                # <-- НОВОЕ: Бизнес-логика вынесена из монолитного llm.py
│   ├── agent/
│   │   ├── prompts.py       # Промпты для LLM (версионируемые)
│   │   ├── llm_client.py    # Единая точка вызова Ollama с гарантией JSON-ответа
│   │   └── parse_notes.py   # Извлечение ограничений из свободного текста клиента
│   ├── retrieval.py         # Выбор лучших вариантов упражнений (с учетом контекста client:<id>)
│   ├── rule_engine.py       # Жесткая валидация черновика плана (безопасность)
│   ├── weight_updater.py    # Обновление контекстных весов при утверждении (Замыкание Flywheel)
│   ├── plan_diff.py         # Вычисление разницы между черновиком ИИ и итоговой версией тренера
│   └── plan_service.py      # Оркестратор генерации плана (Retrieval → LLM → Rule Engine → Save)
│
├── routers/                 # API эндпоинты, разделенные по доменам (только HTTP-логика):
│   ├── __init__.py          # (Пустой файл, делает папку модулем)
│   ├── auth.py              # /api/auth/register, /api/auth/login
│   ├── users.py             # /api/users/profile
│   ├── exercises.py         # /api/exercises
│   ├── trainers.py          # /api/trainer/clients, /api/trainer/plans/{id}/approve
│   ├── admins.py            # /api/admin/clients
│   ├── plans.py             # /api/plans/generate_draft, /api/plans/{id}, /api/plans/{id}/approve
│   └── public.py            # /api/trainers
│   # (legacy_workouts.py УДАЛЕН во избежание дублирования логики)
│
└── schemas/                 # Pydantic модели для валидации запросов/ответов:
    ├── __init__.py          # Экспорт всех схем для удобного импорта
    ├── auth.py              # UserRegister, UserLogin, TokenResponse
    ├── users.py             # UserProfile, UserProfileUpdate, ClientResponse
    ├── exercises.py         # ExerciseCreate, ExerciseResponse
    ├── plans.py             # WeeklyPlanDraft, TrainingDay, PlannedExercise, WorkoutTemplate*
    └── trainers.py          # AssignWorkoutRequest
```
