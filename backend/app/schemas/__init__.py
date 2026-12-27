"""
Единая точка экспорта для всех Pydantic схем.
Позволяет импортировать модели напрямую из app.schemas.
"""

from .auth import (
    ChangePasswordRequest,
    EmailRequest,
    InviteTrainerRequest,
    MessageResponse,
    PasswordPolicyResponse,
    PasswordResetRequest,
    SessionInfo,
    TokenActionRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
)

from .users import (
    ClientResponse,
    NotesInsight,
    PublicTrainerResponse,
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
    "ChangePasswordRequest",
    "EmailRequest",
    "InviteTrainerRequest",
    "MessageResponse",
    "PasswordPolicyResponse",
    "PasswordResetRequest",
    "SessionInfo",
    "TokenActionRequest",
    "UserRegister",
    "UserLogin",
    "TokenResponse",
    "UserProfile",
    "UserProfileUpdate",
    "ClientResponse",
    "PublicTrainerResponse",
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
