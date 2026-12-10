from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models import User, Exercise, WorkoutTemplate, AssignedWorkout
from app.auth import get_password_hash, verify_password, create_access_token, get_current_user

from app.schemas import (
    UserRegister, UserLogin, TokenResponse, 
    UserProfile, WorkoutPlan,
    ExerciseCreate, ExerciseResponse, WorkoutTemplateCreate, WorkoutTemplateResponse,
    ClientResponse, AssignWorkoutRequest
)

from app.llm import parse_notes, generate_workout_explanation

app = FastAPI(title="Fitness AI API", version="1.0.0")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# ЭНДПОИНТЫ АВТОРИЗАЦИИ 
# ==========================================

@app.post("/api/auth/register", response_model=TokenResponse, tags=["Auth"])
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email уже зарегистрирован")
    
    new_user = User(
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        role=user_in.role,
        trainer_id=user_in.trainer_id
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return TokenResponse(
        access_token=create_access_token(data={"sub": str(new_user.id)}),
        user={"id": new_user.id, "email": new_user.email, "full_name": new_user.full_name, "role": new_user.role}
    )

@app.post("/api/auth/login", response_model=TokenResponse, tags=["Auth"])
def login(user_in: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_in.email).first()
    if not user or not verify_password(user_in.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    
    return TokenResponse(
        access_token=create_access_token(data={"sub": str(user.id)}),
        user={"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}
    )

# ==========================================
# ЭНДПОИНТЫ ИИ (ВРЕМЕННЫЕ, ПОКА НЕ ПЕРЕВЕДЕМ В БД)
# ==========================================

EXERCISES_DB = [
    {"exercise_id": 1, "name": "Отжимания от стены", "muscle_group": "chest", "impact": "low", "place": "any"},
    {"exercise_id": 2, "name": "Тяга эспандера к поясу", "muscle_group": "back", "impact": "low", "place": "any"},
    {"exercise_id": 3, "name": "Приседания без веса", "muscle_group": "legs", "impact": "medium", "place": "any"},
    {"exercise_id": 4, "name": "Планка", "muscle_group": "core", "impact": "low", "place": "any"},
    {"exercise_id": 5, "name": "Жим гантелей сидя", "muscle_group": "shoulders", "impact": "medium", "place": "gym"},
]

def select_exercises(profile: UserProfile, insight) -> list[dict]:
    candidates = [e for e in EXERCISES_DB if e["place"] in ["any", profile.workout_type]]
    if insight.after_sport_today:
        candidates = [e for e in candidates if e["impact"] != "high"]
    return [{"exercise_id": e["exercise_id"], "name": e["name"], "sets": 3, "reps": "10-12", "rest_sec": 60} for e in candidates[:4]]

@app.post("/api/workouts/generate", response_model=WorkoutPlan, tags=["Workouts"])
def generate_workout(profile: UserProfile, db: Session = Depends(get_db)):
    insight = parse_notes(profile.notes)
    
    all_exercises = db.query(Exercise).all()
    
    candidates = [
        {
            "exercise_id": ex.id,
            "name": ex.name,
            "muscle_group": ex.muscle_group,
            "equipment": ex.equipment,
            "tags": ex.tags or []
        }
        for ex in all_exercises
    ]
    
    if insight.after_sport_today or "legs" in insight.fatigued_areas:
        candidates = [c for c in candidates if c["muscle_group"] != "legs" or "low_impact" in c["tags"]]
    
    selected_exercises = candidates[:5]
    
    if not selected_exercises:
        selected_exercises = candidates[:3] 
    
    plan = generate_workout_explanation(profile, selected_exercises, insight.recommended_intensity)
    return plan

# ==========================================
# ЭНДПОИНТЫ БИБЛИОТЕКИ УПРАЖНЕНИЙ
# ==========================================

@app.get("/api/exercises", response_model=list[ExerciseResponse], tags=["Exercises"])
def get_exercises(db: Session = Depends(get_db)):
    """Получить все упражнения из БД"""
    return db.query(Exercise).all()

@app.post("/api/exercises", response_model=ExerciseResponse, tags=["Exercises"])
def create_exercise(
    exercise: ExerciseCreate, 
    current_user: User = Depends(get_current_user), 
    db: Session = Depends(get_db)
):
    """Добавить новое упражнение (только для авторизованных)"""
    db_exercise = Exercise(
        name=exercise.name,
        muscle_group=exercise.muscle_group,
        equipment=exercise.equipment,
        description=exercise.description,
        tags=exercise.tags,
        created_by=current_user.id
    )
    db.add(db_exercise)
    db.commit()
    db.refresh(db_exercise)
    return db_exercise

# ==========================================
# ЭНДПОИНТЫ ШАБЛОНОВ ТРЕНИРОВОК
# ==========================================

@app.post("/api/trainer/templates", response_model=WorkoutTemplateResponse, tags=["Templates"])
def create_template(
    template: WorkoutTemplateCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Создать шаблон тренировки (привязывается к тренеру)"""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Только тренер может создавать шаблоны")
    
    db_template = WorkoutTemplate(
        trainer_id=current_user.id,
        name=template.name,
        description=template.description,
        target_intensity=template.target_intensity,
        exercises=[ex.dict() for ex in template.exercises],
        is_ai_generated=template.is_ai_generated
    )
    db.add(db_template)
    db.commit()
    db.refresh(db_template)
    
    # Преобразуем дату в строку для JSON
    result = WorkoutTemplateResponse.from_orm(db_template)
    result.created_at = db_template.created_at.isoformat()
    return result

@app.get("/api/trainer/templates", response_model=list[WorkoutTemplateResponse], tags=["Templates"])
def get_my_templates(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить все шаблоны текущего тренера"""
    templates = db.query(WorkoutTemplate).filter(WorkoutTemplate.trainer_id == current_user.id).all()
    
    result = []
    for t in templates:
        resp = WorkoutTemplateResponse.from_orm(t)
        resp.created_at = t.created_at.isoformat()
        result.append(resp)
    return result

@app.get("/api/trainer/clients", response_model=list[ClientResponse], tags=["Trainer"])
def get_my_clients(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить список всех клиентов текущего тренера"""
    if current_user.role not in ["trainer", "admin"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    
    clients = db.query(User).filter(
        User.trainer_id == current_user.id,
        User.role == "client"
    ).all()
    return clients


@app.post("/api/trainer/assign", tags=["Trainer"])
def assign_workout_to_client(
    req: AssignWorkoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Назначить шаблон тренировки клиенту на конкретную дату"""
    template = db.query(WorkoutTemplate).filter(
        WorkoutTemplate.id == req.template_id,
        WorkoutTemplate.trainer_id == current_user.id
    ).first()
    
    if not template:
        raise HTTPException(status_code=404, detail="Шаблон тренировки не найден")
    
    client = db.query(User).filter(
        User.id == req.client_id,
        User.trainer_id == current_user.id
    ).first()
    
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    
    try:
        scheduled_date_obj = datetime.strptime(req.scheduled_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Неверный формат даты. Используйте YYYY-MM-DD")
    
    assignment = AssignedWorkout(
        client_id=req.client_id,
        template_id=req.template_id,
        scheduled_date=scheduled_date_obj,
        status="pending"
    )
    
    db.add(assignment)
    db.commit()
    
    return {"message": f"Тренировка '{template.name}' успешно назначена клиенту {client.full_name} на {req.scheduled_date}"}

# ==========================================
# ЭНДПОИНТЫ ДЛЯ ВЫБОРА ТРЕНЕРА (ДЛЯ КЛИЕНТОВ)
# ==========================================

@app.get("/api/trainers", response_model=list[ClientResponse], tags=["Public"])
def get_all_trainers(db: Session = Depends(get_db)):
    """Получить список всех тренеров (нужно для регистрации клиента)"""
    return db.query(User).filter(User.role == "trainer").all()


# ==========================================
# АДМИНСКИЕ ЭНДПОИНТЫ
# ==========================================

@app.get("/api/admin/clients", response_model=list[ClientResponse], tags=["Admin"])
def get_all_clients(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Админ: получить всех клиентов в системе"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен. Только для администраторов.")
    return db.query(User).filter(User.role == "client").all()


@app.put("/api/admin/clients/{client_id}/reassign", tags=["Admin"])
def reassign_client(
    client_id: int,
    new_trainer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Админ: переназначить клиента другому тренеру"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен.")
    
    client = db.query(User).filter(User.id == client_id, User.role == "client").first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
        
    trainer = db.query(User).filter(User.id == new_trainer_id, User.role == "trainer").first()
    if not trainer:
        raise HTTPException(status_code=404, detail="Тренер не найден")
        
    client.trainer_id = new_trainer_id
    db.commit()
    return {"message": f"Клиент {client.full_name} переназначен тренеру {trainer.full_name}"}


@app.delete("/api/admin/clients/{client_id}", tags=["Admin"])
def delete_client(
    client_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Админ: удалить клиента из системы"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен.")
    
    client = db.query(User).filter(User.id == client_id, User.role == "client").first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
        
    db.delete(client)
    db.commit()
    return {"message": f"Клиент {client.full_name} удален"}