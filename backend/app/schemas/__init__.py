"""
Единая точка экспорта для всех Pydantic схем.
Позволяет импортировать модели напрямую из app.schemas
"""

from .auth import UserRegister, UserLogin, TokenResponse
from .users import UserProfile, UserProfileUpdate, ClientResponse
from .exercises import ExerciseCreate, ExerciseResponse
from .plans import (
    WorkoutItem,
    WorkoutPlan,
    WorkoutTemplateCreate,
    WorkoutTemplateResponse,
    PlannedExercise,
    TrainingDay,
    WeeklyPlanDraft,
    SingleWorkoutRequest,
    SingleWorkoutExercise,
    SingleWorkoutDraft,
)
from .trainers import AssignWorkoutRequest

__all__ = [
    "UserRegister", "UserLogin", "TokenResponse",
    "UserProfile", "UserProfileUpdate", "ClientResponse",
    "ExerciseCreate", "ExerciseResponse",
    "WorkoutItem", "WorkoutPlan",
    "WorkoutTemplateCreate", "WorkoutTemplateResponse",
    "PlannedExercise", "TrainingDay", "WeeklyPlanDraft",
    "SingleWorkoutRequest", "SingleWorkoutExercise", "SingleWorkoutDraft",
    "AssignWorkoutRequest",
]