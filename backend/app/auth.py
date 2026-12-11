"""
Модуль аутентификации и авторизации.
Содержит конфигурацию, утилиты для работы с паролями/JWT и зависимости FastAPI.
"""
import os
from datetime import datetime, timedelta
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

load_dotenv()

# ==========================================
#  КОНФИГУРАЦИЯ
# ==========================================
SECRET_KEY = os.getenv("SECRET_KEY", "fallback-secret-key-change-me-in-production")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_DAYS = int(os.getenv("ACCESS_TOKEN_EXPIRE_DAYS", "7"))

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()


# ==========================================
#  УТИЛИТЫ ДЛЯ РАБОТЫ С ПАРОЛЯМИ
# ==========================================
def get_password_hash(password: str) -> str:
    """Хэширует пароль с использованием bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверяет соответствие открытого пароля сохраненному хэшу."""
    return pwd_context.verify(plain_password, hashed_password)


# ==========================================
# УТИЛИТЫ ДЛЯ РАБОТЫ С JWT-ТОКЕНАМИ
# ==========================================
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Создает JWT-токен доступа.
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


# ==========================================
# ЗАВИСИМОСТИ FASTAPI (DEPENDENCIES)
# ==========================================
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """
    Зависимость для получения текущего авторизованного пользователя из JWT-токена.
    Выбрасывает HTTP 401, если токен невалиден или пользователь не найден.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Неверные учетные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # Декодируем токен
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id_str = payload.get("sub")
        if user_id_str is None:
            raise credentials_exception

        # Преобразуем в int (добавили обработку ValueError на случай поврежденного токена)
        user_id = int(user_id_str)

    except (JWTError, ValueError):
        raise credentials_exception

    # Ищем пользователя в БД
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception

    return user