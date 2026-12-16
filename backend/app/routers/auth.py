from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.schemas import UserRegister, UserLogin, TokenResponse
from app.auth import get_password_hash, verify_password, create_access_token

router = APIRouter(prefix="/api/auth", tags=["Auth"])

@router.post("/register", response_model=TokenResponse)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    if user_in.role == "client":
        if user_in.trainer_id is None:
            raise HTTPException(status_code=400, detail="Выберите тренера")
        trainer = db.query(User).filter(
            User.id == user_in.trainer_id,
            User.role == "trainer",
        ).first()
        if not trainer:
            raise HTTPException(status_code=400, detail="Тренер не найден")
    elif user_in.trainer_id is not None:
        raise HTTPException(status_code=400, detail="trainer_id применим только для клиента")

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

@router.post("/login", response_model=TokenResponse)
def login(user_in: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_in.email).first()
    if not user or not verify_password(user_in.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    
    return TokenResponse(
        access_token=create_access_token(data={"sub": str(user.id)}),
        user={"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}
    )
