# Fitness AI — структура проекта

Платформа персональных тренировочных планов: **ИИ предлагает → база упражнений
ограничивает → тренер утверждает → система учится на решениях тренера**.

- Бэкенд: Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL, Alembic, локальная LLM через Ollama.
- Фронтенд: React 19, TypeScript, Vite, Tailwind CSS, React Router.
- Архитектурные рамки и требования: [`backend/ТЗ.md`](backend/ТЗ.md).

---

## 1. Структура репозитория

```text
fitnes/
├── PROJECT_STRUCTURE.md        # этот документ
├── EXERCISE_DB_ANALYSIS.md     # анализ открытых баз упражнений
├── backend/                    # FastAPI-сервис
│   ├── app/
│   │   ├── main.py             # сборка приложения: CORS, gzip, роутеры
│   │   ├── database.py         # engine, SessionLocal, get_db
│   │   ├── models.py           # ORM-модели (users, exercises, plans, версии…)
│   │   ├── auth.py             # JWT, bcrypt, get_current_user
│   │   ├── core/config.py      # настройки из .env
│   │   ├── routers/            # HTTP-слой
│   │   ├── schemas/            # Pydantic-схемы запросов и ответов
│   │   └── services/           # бизнес-логика и ИИ-агент
│   ├── alembic/                # миграции схемы БД
│   ├── tests/                  # pytest
│   ├── seed_from_free_exercise_db.py
│   ├── requirements.txt
│   ├── alembic.ini
│   └── .env.example
└── frontend/                   # SPA-клиент
    ├── src/
    │   ├── api/                # типизированный клиент REST API
    │   ├── components/         # дизайн-система и общие компоненты
    │   ├── lib/                # хуки и утилиты (даты, объёмы, справочники)
    │   └── pages/              # экраны приложения
    ├── tailwind.config.js
    ├── vite.config.ts
    └── .env.example
```

## 2. Бэкенд

### 2.1. Роутеры (app/routers/)

Модуль Назначение
auth.py Регистрация (только клиент/тренер), вход, выдача JWT
users.py Профиль клиента, фон извлечения ограничений из свободного текста
exercises.py Каталог упражнений: список с поиском и пагинацией, создание
exercise_admin.py Карточка упражнения: GET/PUT /api/exercises/{id} для тренера/админа
media.py Медиа упражнений (ссылки, постеры, основное медиа)
trainers.py Клиенты тренера, планы клиента, legacy-эндпоинт утверждения
admins.py Назначение тренеров, удаление клиентов
plans.py Генерация планов, статус задач, чтение, правки, утверждение, версии, комментарии
workouts.py Разовые тренировки, клиентский журнал (/log, /sessions), сохранение весов
public.py Публичный список тренеров для регистрации
Ключевые эндпоинты workouts.py:

Метод Путь Кто Что делает
POST /api/workouts/generate_single trainer/admin Генерация одной тренировки (SingleWorkoutDraft)
POST /api/workouts/sessions/{id}/approve trainer/admin Утверждение разовой + сохранение весов
POST /api/workouts/log client Логирование выполненного дня (пишет client_performance_logs + plan_data.completed_days)
GET /api/workouts/sessions client История сессий клиента (сгруппировано по session_id)

### 2.2. Сервисы (app/services/)

Генерация плана

Модуль Роль
plan_service.py Задачи генерации: неделя, мезоцикл (4 недели с mesocycle_id), сборка по программе, TTL задач
slot_catalog.py Целевая программа недели: слоты Фулбади 3 дня (упражнение, сеты, повторения, RIR, темп, отдых)
split_templates.py Справочник групп мышц и схем сплитов, объёмы по уровню
slot_planner.py Детерминированная раскладка пула по слотам (если программа не задана)
retrieval.py Отбор упражнений под скелет дня/недели, карантин непригодных записей, FOCUS_SYNONYMS
similarity.py Семантика «ролей» и совпадение упражнений со слотом
rule_engine.py Валидация черновика: дни, противопоказания, дубли, фокус, семантические дубли, объём
weight_updater.py Flywheel весов и правила объёма на мышцу
Агент и профиль

Модуль Роль
agent/prompts.py Системный промпт, скелет сплита, few-shot, EXERCISE_GENERATION_PROMPT, MAX_PROMPT_CHARS
agent/llm_client.py Вызов Ollama со structured output (format=JSON Schema), tenacity + validation retry, PLAN_OPTIONS (num_ctx=6144), EXTRACTION_OPTIONS, EXERCISE_GENERATION_OPTIONS
agent/parse_notes.py Извлечение ограничений из свободного текста
agent/fitness_glossary.py Глоссарий EN→RU для перевода названий упражнений (глоссарий > LLM > кэш)
profile_service.py Фоновая задача извлечения ограничений
name_normalizer.py Нормализация и перевод названий упражнений
Аудит и данные

Модуль Роль
plan_edit_service.py Правки упражнений: update/delete/replace/add; sanitize (ID X)
plan_version_service.py Append-only версии: snapshot, list, revert_to
plan_diff.py KPI правок: change_percentage
audit_service.py Дифф черновик/итог → PlanGenerationLog.diff_stats
comment_service.py Комментарии и контекст для следующих генераций
exercise_enricher.py Обогащение каталога при утверждении (AI → trainer_approved)
media_service.py Медиа (без версионирования, is_primary)
performance_service.py История выполнения: get_last_performances_batch, save_performance

### 2.3. Схема данных

users, exercises, exercise_media, exercise_variant_weights,
weekly_plans, plan_versions, plan_generation_logs, plan_comments,
client_performance_logs.

Поля, важные для генерации и журнала:

exercises.plan_eligible / plan_excluded_reason — карантин записей,
смысл которых нельзя проверить (битые названия, неподтверждённый AI-импорт);

exercises.variant_context — группы мышц, EN-оригинал, источник, провенанс;

weekly_plans.mesocycle_id (UUID блока), mesocycle_week (1–4), phase (calibration/progress/load_progress), tempo;

weekly_plans.plan_data.completed_days (JSONB) — отметки о выполнении дней клиентом:

json
{
"0": {
"session_id": "...",
"performed_at": "2026-12-16T14:32:00+00:00",
"exercise_count": 5,
"day_of_week": 1,
"focus": "Всё тело A"
}
}
client_performance_logs.session_id (UUID) — группировка строк одного дня;

client_performance_logs.{weight_kg, reps_done, sets_done, notes} — фактические данные для flywheel.

### 2.4. Модель генерации

Скелет — 3 тренировки в неделю (Пн/Ср/Пт), остальные дни отдых.

Слоты программы — каждый день содержит фиксированный набор движений
(базовое + изоляция) с параметрами: 2–3 подхода, диапазон повторений,
RIR, темп, отдых. Подбор упражнения — по смыслу: группа мышц + паттерн

ключевые слова + инвентарь.

Параметры мезоцикла — неделя 1 калибровка (RIR 3), недели 2–4
прогрессия (RIR 2). Все 4 недели получают один mesocycle_id → фронт
группирует их в «блок».

Rule engine — предупреждения тренеру, не блокировка: покрытие групп
дня, минимальный объём, семантические дубли (2+ жима / 2+ тяги), уровень,
противопоказания.

Утверждение — версия плана, дифф с черновиком, flywheel весов,
обогащение каталога.

Журнал клиента (POST /api/workouts/log) — пишет client_performance_logs
(фактические веса/повторения) + отметку plan_data.completed_days[day_index].
Фактические веса попадают в get_last_performances_batch → следующая генерация
знает, что клиент реально делал.

### 2.5. Запуск

bash
cd backend
python -m venv venv && venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
Тесты: python -m pytest. Миграции: alembic upgrade head.

## 3. Фронтенд

### 3.1. Маршруты

Путь Роль Экран
/ — Вход и регистрация
/dashboard все Переадресация по роли
/dashboard/admin admin Клиенты и тренеры, переназначение
/dashboard/trainer trainer, admin Клиенты, планы (группировка по мезоциклам), библиотека упражнений
/dashboard/trainer/plans/:planId trainer, admin Редактор недельного плана
/dashboard/trainer/exercises/:exerciseId trainer, admin Карточка упражнения (new — создание)
/dashboard/client client Утверждённый план, журнал тренировок, комментарии

### 3.2. Структура src/

```text

src/
├── api/
│   ├── client.ts        # axios-инстанс + JWT-интерсептор
│   ├── auth.ts          # login, register, logout, getCurrentUser
│   ├── plans.ts         # generate, tasks, details, versions, comments, edit, audit-log
│   ├── workouts.ts      # logClientWorkout, getMySessions  ← NEW
│   ├── resources.ts     # exercises, media, clients, trainers
│   ├── types.ts         # PlanSummary (+ mesocycle_id), WorkoutLogRequest, ...
│   └── index.ts         # barrel export
│
├── components/
│   ├── AppShell.tsx     # каркас, Modal, EmptyState, Spinner
│   ├── Toast.tsx        # уведомления и inline-алерты
│   ├── useToast.ts      # хук уведомлений
│   ├── icons.tsx        # иконки
│   ├── WorkoutLogModal.tsx   # ← NEW: журнал подходов + таймер отдыха
│   └── MesocycleGroup.tsx    # ← NEW: группировка «блок → недели» с прогресс-баром
│
├── lib/
│   ├── content.ts       # русские подписи мышц, инвентаря, паттернов, уровней
│   ├── plan.ts          # объёмы, статусы, parseRir, parseTempo,
│   │                    # groupPlansByMesocycle  ← NEW
│   ├── time.ts          # разбор дат сервера без зоны
│   └── usePlan.ts       # загрузка плана с версиями и комментариями
│
├── pages/
│   ├── AuthPage.tsx
│   ├── TrainerDashboard.tsx    # + MesocycleGroup в expanded-клиенте
│   ├── PlanEditor.tsx          # редактор, история, комментарии
│   ├── ClientDashboard.tsx     # план + WorkoutLogModal + «Выполнено» badge
│   └── AdminDashboard.tsx
│
├── App.tsx
└── index.css

```

### 3.3. Дизайн-система

палитра: slate для нейтрального, emerald — основной бренд-цвет;

типографика: Manrope для заголовков, Inter для текста;

компонентные классы в index.css: card, btn-primary, btn-secondary,
btn-ghost, btn-sm, input, label, chip, badge, stat-label,
stat-value;

адаптивность от 320 px, модалки-шторки на мобильных;

доступность: видимый focus-ring, aria-live у тостов, aria-modal у модалок,
уважение prefers-reduced-motion.

### 3.4. Ключевые UI-потоки

Тренер:

TrainerDashboard → список клиентов, карточки со статусами.

«Сгенерировать» → GeneratePlanDialog (single/week/month).

«Планы» → раскрывается блок: groupPlansByMesocycle(plans) →
MesocycleGroup с прогресс-баром и списком недель.

PlanEditor → редактор дня, sidebar «История / Комментарии»,
approve-модалка с warnings и diff_stats / enrich_stats.

Клиент:

ClientDashboard → список планов (только approved).

Выбор плана → рендер дней.

На каждом дне: completed_days[dayIndex] есть → badge
«Выполнено · <дата>» + кнопка «Повторить»; нет → кнопка
«🏋️ Начать тренировку» → WorkoutLogModal.

WorkoutLogModal: для каждого упражнения поля подходы / повторы / вес / заметка,
кнопка «Отдых» с таймером, итог «Завершить (N/M сетов)».

После сохранения → POST /api/workouts/log → openPlan(selected.id) →
карточка дня обновляется, появляется badge «Выполнено».

### 3.5. Запуск

bash
cd frontend
npm install
copy .env.example .env # VITE_API_URL
npm run dev # http://localhost:5173
npm run build && npm run lint
