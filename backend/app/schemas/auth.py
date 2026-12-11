from pydantic import BaseModel, Field, EmailStr
from typing import Literal, Optional

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, description="Минимум 6 символов")
    full_name: str
    role: Literal["admin", "trainer", "client"] = Field(description="Роль пользователя")
    trainer_id: Optional[int] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict