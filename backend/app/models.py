from sqlalchemy import Column, Integer, String, ForeignKey, JSON, DateTime, Boolean, Date, Numeric, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, nullable=False)  # admin, trainer, client
    trainer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    age = Column(Integer, nullable=True)
    fitness_level = Column(String, nullable=True)
    additional_sports = Column(JSON, default=[])
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Отношения
    clients = relationship("User", backref="trainer", remote_side=[id])
    templates = relationship("WorkoutTemplate", back_populates="trainer")

class Exercise(Base):
    __tablename__ = "exercises"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    muscle_group = Column(String, nullable=False)
    equipment = Column(String, nullable=True)
    difficulty = Column(String, nullable=True)
    video_url = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    tags = Column(JSON, default=[])
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

class WorkoutTemplate(Base):
    __tablename__ = "workout_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    trainer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    target_intensity = Column(String, nullable=True)
    exercises = Column(JSON, nullable=False)
    is_ai_generated = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    trainer = relationship("User", back_populates="templates")
    assignments = relationship("AssignedWorkout", back_populates="template")

class AssignedWorkout(Base):
    __tablename__ = "assigned_workouts"
    
    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    template_id = Column(Integer, ForeignKey("workout_templates.id"), nullable=False)
    scheduled_date = Column(Date, nullable=False)
    status = Column(String, default="pending")  # pending, completed, skipped
    assigned_at = Column(DateTime, default=datetime.utcnow)
    
    template = relationship("WorkoutTemplate", back_populates="assignments")
    logs = relationship("ExerciseLog", back_populates="assigned_workout")

class ExerciseLog(Base):
    __tablename__ = "exercise_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    assigned_workout_id = Column(Integer, ForeignKey("assigned_workouts.id"), nullable=False)
    exercise_id = Column(Integer, ForeignKey("exercises.id"), nullable=False)
    set_number = Column(Integer, nullable=False)
    weight_kg = Column(Numeric(5, 2), nullable=True)
    reps_completed = Column(Integer, nullable=True)
    rpe = Column(Integer, nullable=True)  # 1-10
    notes = Column(Text, nullable=True)
    logged_at = Column(DateTime, default=datetime.utcnow)
    
    assigned_workout = relationship("AssignedWorkout", back_populates="logs")
    exercise = relationship("Exercise")