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
│   ├── setup_db.py          # Скрипт инициализации БД (create_all)
│   ├── seed_exercises_advanced.py # Скрипт наполнения БД упражнениями
│   └── create_admin.py      # Скрипт создания администратора
├── frontend/                # React (Vite + TypeScript) фронтенд
│   ├── src/
│   │   ├── api/             # Клиент для запросов к API (axios)
│   │   ├── pages/           # Страницы приложения (Dashboard, Auth)
│   │   └── App.tsx          # Настройка React Router и защита роутов
│   └── package.json
└── PROJECT_STRUCTURE.md     # ЭТОТ ФАЙЛ
```

## Структура Backend (backend/app/)

```
app/
├── main.py                  # Точка входа. Инициализация FastAPI, CORS и подключение роутеров.
├── database.py              # Настройка SQLAlchemy Engine и функции сессий (get_db, get_db_session).
├── models.py                # SQLAlchemy ORM модели (Таблицы БД).
├── auth.py                  # Логика аутентификации: хэширование паролей, JWT, зависимость get_current_user.
├── llm.py                   # Ядро ИИ: промпты, вызов Ollama, асинхронная задача generate_plan_task, Rule Engine.
│
├── routers/                 # API эндпоинты, разделенные по доменам:
│   ├── __init__.py          # (Пустой файл, делает папку модулем)
│   ├── auth.py              # /api/auth/register, /api/auth/login
│   ├── users.py             # /api/users/profile (обновление профиля + LLM экстракция)
│   ├── exercises.py         # /api/exercises (получение и создание упражнений)
│   ├── trainers.py          # /api/trainer/clients, /api/trainer/plans/{id}/approve
│   ├── admins.py            # /api/admin/clients (управление клиентами)
│   ├── plans.py             # /api/plans/generate_draft, /api/plans/tasks/{id}, /api/plans/{id}
│   ├── public.py            # /api/trainers (публичный список тренеров для регистрации)
│   └── legacy_workouts.py   # Временный роутер для старой логики генерации (пока не удален)
│
└── schemas/                 # Pydantic модели для валидации запросов/ответов:
    ├── __init__.py          # Экспорт всех схем для удобного импорта
    ├── auth.py              # UserRegister, UserLogin, TokenResponse
    ├── users.py             # UserProfile, UserProfileUpdate, ClientResponse
    ├── exercises.py         # ExerciseCreate, ExerciseResponse
    ├── plans.py             # WeeklyPlanDraft, TrainingDay, PlannedExercise, WorkoutTemplate*
    └── trainers.py          # AssignWorkoutRequest
```
