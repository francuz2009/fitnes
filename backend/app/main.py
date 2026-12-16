"""Точка входа FastAPI-приложения."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.core.config import settings
from app.routers import (
    admins,
    auth,
    exercise_admin,
    exercises,
    plans,
    public,
    trainers,
    users,
    workouts,
)
from app.routers import media as media_router

app = FastAPI(title="Fitness AI API", version="1.0.0")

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


@app.get("/")
def root() -> dict:
    return {"message": "Fitness AI API is running", "docs": "/docs"}
