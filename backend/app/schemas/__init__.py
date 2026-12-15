"""
Единая точка экспорта для всех Pydantic схем.
Позволяет импортировать модели напрямую из app.schemas.
"""

from .auth import (
    TokenResponse,
    UserLogin,
    UserRegister,
)

from .users import (
    ClientResponse,
    NotesInsight,
    UserProfile,
    UserProfileUpdate,
)

from .exercises import (
    ExerciseCreate,
    ExerciseResponse,
)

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
    PlanPeriod,
    GeneratePlanRequest,
    ExerciseUpdateRequest,
    ExerciseReplaceRequest,
    ExerciseAddRequest,
    PlanCommentCreate,
    PlanCommentResponse,
    PlanVersionSummary,
    PlanVersionDetail,
    RevertResponse,
)

from .media import (
    ExerciseMediaCreate,
    ExerciseMediaResponse,
    ExerciseMediaUpdate,
)

from .workout import (
    GeneratedExercise,
    GeneratedExerciseList,
)

from .trainers import AssignWorkoutRequest


__all__ = [
    "UserRegister",
    "UserLogin",
    "TokenResponse",
    "UserProfile",
    "UserProfileUpdate",
    "ClientResponse",
    "NotesInsight",
    "ExerciseCreate",
    "ExerciseResponse",
    "WorkoutItem",
    "WorkoutPlan",
    "WorkoutTemplateCreate",
    "WorkoutTemplateResponse",
    "PlannedExercise",
    "TrainingDay",
    "WeeklyPlanDraft",
    "SingleWorkoutRequest",
    "SingleWorkoutExercise",
    "SingleWorkoutDraft",
    "PlanPeriod",
    "GeneratePlanRequest",
    "ExerciseUpdateRequest",
    "ExerciseReplaceRequest",
    "ExerciseAddRequest",
    "PlanCommentCreate",
    "PlanCommentResponse",
    "PlanVersionSummary",
    "PlanVersionDetail",
    "RevertResponse",
    "ExerciseMediaCreate",
    "ExerciseMediaResponse",
    "ExerciseMediaUpdate",
    "GeneratedExercise",
    "GeneratedExerciseList",
    "AssignWorkoutRequest",
]