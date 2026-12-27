from pydantic import BaseModel, Field, EmailStr
from typing import Literal


class UserRegister(BaseModel):
    email: EmailStr
    # Полная проверка — в app.core.security_tokens.validate_password:
    # здесь только границы длины, чтобы не отдавать 500 на пустом пароле.
    password: str = Field(min_length=1, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    # Самостоятельная регистрация тренером/админом — privilege escalation.
    # Клиент выбирает тренера; тренеров заводит только админ приглашением.
    role: Literal["client"] = Field(default="client", description="Роль: только client")
    trainer_id: int = Field(description="ID тренера, выбранного клиентом")


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    # Секунды до истечения access-токена — клиент планирует обновление.
    expires_in: int = 0
    user: dict


class MessageResponse(BaseModel):
    """Ответ без чувствительных деталей (анти-энумерация аккаунтов)."""

    message: str


class TokenActionRequest(BaseModel):
    token: str = Field(min_length=16, max_length=200)


class EmailRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    token: str = Field(min_length=16, max_length=200)
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class InviteTrainerRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)


class PasswordPolicyResponse(BaseModel):
    min_length: int
    max_length: int
    classes_required: int
    blocked_common: bool


class SessionInfo(BaseModel):
    """Публичная информация о текущем пользователе (без секретов)."""

    id: int
    email: str
    full_name: str
    role: str
    email_verified: bool
    must_change_password: bool
