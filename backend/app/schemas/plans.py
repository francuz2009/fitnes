from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator


# --- Legacy / Простые планы ---
class WorkoutItem(BaseModel):
    exercise_id: int
    name: str
    sets: int
    reps: str
    rest_sec: int
    coach_note: str


class WorkoutPlan(BaseModel):
    title: str
    summary: str
    intensity: Literal["low", "medium", "high"]
    items: List[WorkoutItem]


# --- Шаблоны тренировок ---
class TemplateExerciseItem(BaseModel):
    exercise_id: int
    sets: int
    reps: str
    rest_sec: int
    notes: str = ""


class WorkoutTemplateCreate(BaseModel):
    name: str
    description: str = ""
    target_intensity: str
    exercises: list[TemplateExerciseItem]
    is_ai_generated: bool = False


class WorkoutTemplateResponse(BaseModel):
    id: int
    name: str
    description: str
    target_intensity: str
    exercises: list[dict]
    is_ai_generated: bool
    created_at: str
    model_config = {"from_attributes": True}


# --- Недельные планы ---
class PlannedExercise(BaseModel):
    exercise_variant_id: int
    exercise_name: str
    sets: int = Field(ge=1, le=20)
    reps: str = Field(min_length=1, max_length=50)
    rest_sec: int = Field(ge=0, le=600)
    intensity_note: str = Field(min_length=1, max_length=200)
    rationale: str = Field(min_length=5, max_length=500)
    weight_kg: float | None = None


class TrainingDay(BaseModel):
    day_of_week: int  # 1=Понедельник, 7=Воскресенье
    focus: str
    exercises: list[PlannedExercise]


class QualityCheck(BaseModel):
    code: str
    passed: bool
    detail: str


class PlanQualityReport(BaseModel):
    checks: list[QualityCheck]
    exercise_count: int
    training_days: int


class WeeklyPlanDraft(BaseModel):
    week_number: int
    days: list[TrainingDay]
    agent_notes: str
    warnings: list[str] = []
    quality_report: PlanQualityReport | None = None


# --- Разовые тренировки (Workout Builder) ---
class SingleWorkoutRequest(BaseModel):
    focus: str = Field(
        description="Группа мышц или цель (например, 'legs', 'chest', 'full_body')"
    )
    exercise_count: int = Field(
        ge=1, le=10, description="Желаемое количество упражнений"
    )
    duration_minutes: int | None = None
    comments: str = ""


class SingleWorkoutExercise(BaseModel):
    exercise_variant_id: int
    exercise_name: str
    sets: int = Field(ge=1, le=20)
    reps: str = Field(min_length=1, max_length=50)
    rest_sec: int = Field(ge=0, le=600)
    intensity_note: str = Field(min_length=1, max_length=200)
    rationale: str = Field(min_length=5, max_length=500)
    weight_kg: float | None = None


class SingleWorkoutDraft(BaseModel):
    focus: str
    estimated_duration_min: int
    exercises: list[SingleWorkoutExercise]
    agent_notes: str
    warnings: list[str] = []


# --- Комментарии (ТЗ 3.5) ---
class PlanCommentCreate(BaseModel):
    comment_text: str = Field(min_length=1, max_length=1000)
    exercise_variant_id: int | None = Field(
        default=None,
        description="Привязка к конкретному упражнению в плане",
    )
    day_index: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Индекс дня в plan_data['days'] (0-based)",
    )


class PlanCommentResponse(BaseModel):
    id: int
    plan_id: int
    exercise_variant_id: int | None
    day_index: int | None
    author_role: str
    author_id: int
    author_name: str
    comment_text: str
    created_at: str


# --- Период генерации (single | week | month) ---
class PlanPeriod(str, Enum):
    single = "single"
    week = "week"
    month = "month"


class GeneratePlanRequest(BaseModel):
    """
    Единая точка генерации. Параметры валидируются в зависимости от period:
      - single: обязательны focus + exercise_count, duration_minutes опционально
      - week / month: focus и exercise_count не применимы, weekly_sessions опционален
    """
    client_id: int
    period: PlanPeriod

    # Только для single
    focus: str | None = Field(
        default=None,
        description="Обязательно для period=single: legs/chest/full_body/...",
    )
    exercise_count: int | None = Field(
        default=None, ge=1, le=15,
        description="Только для single: сколько упражнений в тренировке",
    )
    duration_minutes: int | None = Field(
        default=None, ge=10, le=180,
        description="Только для single: целевая длительность",
    )

    # Только для week/month
    weekly_sessions: int | None = Field(
        default=None, ge=1, le=7,
        description="Только для week/month: переопределяет client.weekly_sessions",
    )

    @model_validator(mode="after")
    def _validate_period_fields(self) -> "GeneratePlanRequest":
        if self.period == PlanPeriod.single:
            if not self.focus:
                raise ValueError("focus обязателен для period=single")
            if self.exercise_count is None:
                raise ValueError("exercise_count обязателен для period=single")
            if self.weekly_sessions is not None:
                raise ValueError("weekly_sessions не применим для period=single")
        else:
            if self.focus is not None:
                raise ValueError("focus применим только для period=single")
            if self.exercise_count is not None:
                raise ValueError("exercise_count применим только для period=single")
            if self.duration_minutes is not None:
                raise ValueError("duration_minutes применим только для period=single")
        return self


# --- Атомарное редактирование (тренер правит после генерации) ---
class ExerciseUpdateRequest(BaseModel):
    """Частичное обновление упражнения. exclude_unset=True — меняем только переданные."""
    sets: int | None = Field(default=None, ge=1, le=20)
    reps: str | None = Field(default=None, max_length=50)
    rest_sec: int | None = Field(default=None, ge=0, le=600)
    intensity_note: str | None = None
    weight_kg: float | None = Field(default=None, ge=0, le=500)
    rationale: str | None = None


class ExerciseReplaceRequest(BaseModel):
    """Замена упражнения на другой variant из БД."""
    new_variant_id: int
    reason: str | None = Field(default=None, max_length=500)


class NewExercisePayload(BaseModel):
    """Создать новое упражнение и сразу добавить в план."""
    name: str = Field(min_length=2, max_length=200)
    primary_muscles: list[str] = Field(min_length=1, max_length=3)
    equipment: list[str] = Field(default_factory=list)
    difficulty: str = Field(default="intermediate")
    movement_pattern: str | None = None


class ExerciseAddRequest(BaseModel):
    """Либо exercise_variant_id (из БД), либо new_exercise (создать)."""
    exercise_variant_id: int | None = None
    new_exercise: NewExercisePayload | None = None

    sets: int = Field(default=3, ge=1, le=20)
    reps: str = Field(default="10-12", max_length=50)
    rest_sec: int | None = Field(default=60, ge=0, le=600)
    intensity_note: str | None = None
    weight_kg: float | None = Field(default=None, ge=0, le=500)
    rationale: str = ""

    @model_validator(mode="after")
    def _exactly_one(self) -> "ExerciseAddRequest":
        if (self.exercise_variant_id is None) == (self.new_exercise is None):
            raise ValueError(
                "Нужно указать РОВНО ОДНО: exercise_variant_id ИЛИ new_exercise"
            )
        return self


# --- История версий (ТЗ 3.4) ---
class PlanVersionSummary(BaseModel):
    id: int
    plan_id: int
    version_number: int
    status_snapshot: str
    change_source: str
    changed_by_user_id: int | None
    changed_by_name: str | None
    reason: str | None
    created_at: str


class PlanVersionDetail(PlanVersionSummary):
    plan_data: dict


class RevertResponse(BaseModel):
    message: str
    plan_id: int
    new_version_id: int
    new_version_number: int
    reverted_to_version_number: int

class PlanSummary(BaseModel):
    id: int
    week_start_date: str
    status: str
    ai_model_version: str
    created_at: str
    approved_at: str | None
    mesocycle_id: str | None = None
    mesocycle_week: int | None = None
    phase: str | None = None
    model_config = {"from_attributes": True}

class RegenerateDayRequest(BaseModel):
    feedback: str | None = Field(
        default=None, max_length=2000,
        description="Что изменить в дне (опционально). Пусто — альтернативный вариант.",
    )
