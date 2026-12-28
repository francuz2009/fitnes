from sqlalchemy import Column, Integer, String, ForeignKey, Boolean, DateTime, Float, Text, Enum as SQLEnum, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.database import Base

# ==========================================
# ENUMS (Типы данных для PostgreSQL)
# ==========================================

class FitnessLevelEnum(str, enum.Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"

class IntensityEnum(str, enum.Enum):
    low = "low"
    moderate = "moderate"
    high = "high"

class PlanStatusEnum(str, enum.Enum):
    draft_ai = "draft_ai"
    edited = "edited"
    approved = "approved"

class MediaTypeEnum(str, enum.Enum):
    image = "image"
    video_link = "video_link"
    gif = "gif"

class AuthorRoleEnum(str, enum.Enum):
    client = "client"
    trainer = "trainer"

class OneTimeTokenPurposeEnum(str, enum.Enum):
    """Назначение одноразового токена в письме."""
    email_verification = "email_verification"
    password_reset = "password_reset"
    trainer_invite = "trainer_invite"

# ==========================================
# МОДЕЛИ
# ==========================================

class User(Base):
    """Объединяет Auth и профиль клиента из ТЗ (раздел 3.1)"""
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_trainer_role", "trainer_id", "role"),
    )

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, nullable=False)
    trainer_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Подтверждение email: до подтверждения вход в аккаунт запрещён.
    email_verified = Column(Boolean, nullable=False, default=False, server_default="false")
    email_verified_at = Column(DateTime, nullable=True)
    # Пароль выдан приглашением тренера — нужно принудительно сменить.
    must_change_password = Column(Boolean, nullable=False, default=False, server_default="false")

    # Поля профиля клиента (из ТЗ)
    age = Column(Integer, nullable=True)
    sex = Column(String(16), nullable=True)
    training_goal = Column(String(20), nullable=True)
    fitness_level = Column(SQLEnum(FitnessLevelEnum), nullable=True)
    weekly_sessions = Column(Integer, nullable=True)
    free_text_notes = Column(Text, nullable=True)
    extracted_limitations = Column(JSONB, default=[])
    additional_sport = Column(String, nullable=True)
    additional_sport_intensity = Column(SQLEnum(IntensityEnum), nullable=True)
    additional_sport_sessions = Column(Integer, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Отношения
    clients = relationship("User", backref="trainer", remote_side=[id])
    weekly_plans_as_trainer = relationship("WeeklyPlan", foreign_keys="WeeklyPlan.trainer_id", back_populates="trainer")
    weekly_plans_as_client = relationship("WeeklyPlan", foreign_keys="WeeklyPlan.client_id", back_populates="client")


class Exercise(Base):
    """Каноны и варианты упражнений (раздел 3.6 и 6)"""
    __tablename__ = "exercises"

    id = Column(Integer, primary_key=True, index=True)
    canonical_exercise_id = Column(Integer, ForeignKey("exercises.id"), nullable=True)

    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    primary_muscles = Column(ARRAY(String), default=[])
    movement_pattern = Column(String, nullable=True)
    equipment = Column(ARRAY(String), default=[])
    difficulty_level = Column(String, nullable=True)
    contraindications = Column(ARRAY(String), default=[])

    variant_context = Column(JSONB, default={})
    is_canonical = Column(Boolean, default=False)

    # Пригодность к генерации плана: false для битых/AI-записей,
    # смысл которых нельзя проверить. NULL — проверено.
    plan_eligible = Column(Boolean, nullable=True)
    plan_excluded_reason = Column(String(64), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Отношения
    variants = relationship("Exercise", backref="canonical", remote_side=[id])
    weights = relationship("ExerciseVariantWeight", back_populates="variant")
    media = relationship("ExerciseMedia", back_populates="exercise")


class ExerciseVariantWeight(Base):
    """Контекстные веса вариантов («мат. веса»)"""
    __tablename__ = "exercise_variant_weights"
    __table_args__ = (UniqueConstraint('variant_id', 'context_key', name='uq_variant_context'),)

    id = Column(Integer, primary_key=True, index=True)
    variant_id = Column(Integer, ForeignKey("exercises.id"), nullable=False)
    context_key = Column(String, nullable=False) # "level:beginner", "client:42"
    weight = Column(Float, default=1.0)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    variant = relationship("Exercise", back_populates="weights")


class ExerciseMedia(Base):
    """Медиа в базе упражнений (без версионирования)"""
    __tablename__ = "exercise_media"

    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"), nullable=False)
    media_type = Column(SQLEnum(MediaTypeEnum), nullable=False)
    url = Column(String, nullable=False)
    poster_url = Column(String, nullable=True)
    caption = Column(String, nullable=True)
    is_primary = Column(Boolean, default=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    exercise = relationship("Exercise", back_populates="media")


class WeeklyPlan(Base):
    """Недельные планы (версионирование)"""
    __tablename__ = "weekly_plans"
    __table_args__ = (
        Index("ix_weekly_plans_client_status_week", "client_id", "status", "week_start_date"),
        Index("ix_weekly_plans_trainer_week", "trainer_id", "week_start_date"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    trainer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    week_start_date = Column(DateTime, nullable=False)

    status = Column(SQLEnum(PlanStatusEnum), default=PlanStatusEnum.draft_ai)
    plan_data = Column(JSONB, nullable=False)
    ai_model_version = Column(String, nullable=True)

    # Мезоцикл: номер недели внутри 4-недельного блока, фаза и темп.
    mesocycle_week = Column(Integer, nullable=True)
    phase = Column(String(32), nullable=True)
    tempo = Column(String(32), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    approved_at = Column(DateTime, nullable=True)

    client = relationship("User", foreign_keys=[client_id], back_populates="weekly_plans_as_client")
    trainer = relationship("User", foreign_keys=[trainer_id], back_populates="weekly_plans_as_trainer")
    comments = relationship("PlanComment", back_populates="plan")
    versions = relationship(
        "PlanVersion",
        back_populates="plan",
        order_by="PlanVersion.version_number",
        cascade="all, delete-orphan",
    )
    mesocycle_id = Column(String(36), nullable=True, index=True)


class PlanComment(Base):
    """Комментарии клиента/тренера после утверждения"""
    __tablename__ = "plan_comments"
    __table_args__ = (
        Index("ix_plan_comments_plan_created", "plan_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("weekly_plans.id"), nullable=False)
    exercise_variant_id = Column(Integer, ForeignKey("exercises.id"), nullable=True)
    day_index = Column(Integer, nullable=True)

    author_role = Column(SQLEnum(AuthorRoleEnum), nullable=False)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    comment_text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    plan = relationship("WeeklyPlan", back_populates="comments")
    author = relationship("User")

class ClientPerformanceLog(Base):
    """
    История выполнения упражнений клиентом.
    Используется для подстановки рабочих весов при генерации плана.
    """
    __tablename__ = "client_performance_logs"
    __table_args__ = (
        Index(
            "ix_client_performance_logs_client_variant_performed",
            "client_id",
            "exercise_variant_id",
            "performed_at",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    exercise_variant_id = Column(Integer, ForeignKey("exercises.id"), nullable=False, index=True)

    # Данные выполнения
    weight_kg = Column(Float, nullable=True)
    reps_done = Column(String, nullable=True)
    sets_done = Column(Integer, nullable=True)

    # Метаданные
    performed_at = Column(DateTime, default=datetime.utcnow)
    notes = Column(String, nullable=True)

    # Отношения
    client = relationship("User", foreign_keys=[client_id])
    exercise = relationship("Exercise", foreign_keys=[exercise_variant_id])
    session_id = Column(String(36), nullable=True, index=True)

class PlanGenerationLog(Base):
    """
    Аудит-лог генерации плана.
    Хранит полную историю: от черновика ИИ до финальной версии тренера.
    Необходим для метрики качества и будущего fine-tuning.
    """
    __tablename__ = "plan_generation_logs"

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("weekly_plans.id"), nullable=False, index=True)

    # кто запустил генерацию (тренер/админ)
    initiated_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Метаданные генерации
    model_version = Column(String, nullable=False)
    prompt_version = Column(String, nullable=False, default="unknown")
    prompt_hash = Column(String, nullable=False)
    retrieved_exercise_ids = Column(JSONB, default=[])
    warnings = Column(JSONB, default=[])

    # Данные для сравнения
    draft_data = Column(JSONB, nullable=False)
    approved_data = Column(JSONB, nullable=True)
    diff_stats = Column(JSONB, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Отношения
    plan = relationship("WeeklyPlan", backref="generation_logs")
    initiator = relationship("User", foreign_keys=[initiated_by_user_id])

class PlanVersion(Base):
    """
    Append-only история версий плана.
    Каждое изменение plan_data (генерация, PUT, approve, revert) — новая запись.
    Ни одна версия не удаляется и не перезаписывается.
    """
    __tablename__ = "plan_versions"
    __table_args__ = (
        UniqueConstraint("plan_id", "version_number", name="uq_plan_version_number"),
    )

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(
        Integer,
        ForeignKey("weekly_plans.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number = Column(Integer, nullable=False)
    status_snapshot = Column(String, nullable=False)
    plan_data = Column(JSONB, nullable=False)
    change_source = Column(String, nullable=False)
    changed_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reason = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    plan = relationship("WeeklyPlan", back_populates="versions")
    changed_by = relationship("User", foreign_keys=[changed_by_user_id])


class AuthSession(Base):
    """Серверная сессия обновления токена (refresh-токен в httpOnly-куке).

    Храним только SHA-256 от токена: утечка таблицы не даёт готовых токенов.
    Отзыв строки мгновенно завершает сессию (выход, смена пароля).
    """
    __tablename__ = "auth_sessions"
    __table_args__ = (
        Index("ix_auth_sessions_user_active", "user_id", "revoked_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    revoked_at = Column(DateTime, nullable=True)

    user = relationship("User", foreign_keys=[user_id])


class OneTimeToken(Base):
    """Одноразовый токен из письма: подтверждение email, сброс пароля, приглашение.

    Хранится только SHA-256. Использованный помечается consumed_at и повторно
    не принимается — защита от повторного проигрывания ссылки из письма.
    """
    __tablename__ = "one_time_tokens"
    __table_args__ = (
        Index("ix_one_time_tokens_lookup", "token_hash", "purpose"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    purpose = Column(SQLEnum(OneTimeTokenPurposeEnum), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    consumed_at = Column(DateTime, nullable=True)

    user = relationship("User", foreign_keys=[user_id])


class TrainingTemplate(Base):
    """Снимок плана тренера для повторного применения."""
    __tablename__ = "training_templates"

    id = Column(Integer, primary_key=True)
    trainer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    source_plan_id = Column(Integer, ForeignKey("weekly_plans.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=False, default="")
    plan_data = Column(JSONB, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class PlanReview(Base):
    """Оценка тренером результата генерации плана."""
    __tablename__ = "plan_reviews"

    id = Column(Integer, primary_key=True)
    plan_id = Column(Integer, ForeignKey("weekly_plans.id"), nullable=False, index=True)
    trainer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    rating = Column(Integer, nullable=False)
    edits = Column(String(16), nullable=False)
    notes = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
