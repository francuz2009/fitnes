"""Точка входа FastAPI-приложения."""
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.routers import (
    admins,
    auth,
    exercise_admin,
    exercises,
    plans,
    public,
    trainers,
    training_tools,
    users,
    workouts,
)
from app.routers import media as media_router

app = FastAPI(title="Fitness AI API", version="1.0.0")
logger = logging.getLogger(__name__)


@app.exception_handler(SQLAlchemyError)
async def handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    original = getattr(exc, "orig", None)
    sqlstate = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
    column = getattr(getattr(original, "diag", None), "column_name", None)
    logger.error("Database request failed: type=%s sqlstate=%s", type(exc).__name__, sqlstate)
    if sqlstate in ("42P01", "42703") or (sqlstate == "23502" and column == "source_plan_id"):
        return JSONResponse(status_code=503, content={
            "detail": "Схема базы данных устарела. Примените миграции Alembic.",
        })
    if sqlstate in ("23503", "23505"):
        return JSONResponse(status_code=409, content={
            "detail": "Операция конфликтует с существующими данными.",
        })
    return JSONResponse(status_code=500, content={"detail": "Ошибка работы с базой данных."})

# Каталог и планы — крупные JSON-ответы; gzip сокращает трафик.
app.add_middleware(GZipMiddleware, minimum_size=1000)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Внимание: exercise_admin объявляет GET/PUT /exercises/{id}, поэтому он
# подключается ПОСЛЕ exercises, но ДО media (у media собственный префикс).
app.include_router(auth.router)
app.include_router(exercise_admin.router)
app.include_router(exercises.router)
app.include_router(users.router)
app.include_router(trainers.router)
app.include_router(admins.router)
app.include_router(plans.router)
app.include_router(public.router)
app.include_router(media_router.router)
app.include_router(workouts.router)
app.include_router(training_tools.router)


@app.get("/")
def root() -> dict:
    return {"message": "Fitness AI API is running", "docs": "/docs"}
