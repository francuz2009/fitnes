from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, users, exercises, trainers, admins, plans, public
from app.routers import media as media_router

app = FastAPI(title="Fitness AI API", version="1.0.0")

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключение роутеров
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(exercises.router)
app.include_router(trainers.router)
app.include_router(admins.router)
app.include_router(plans.router)
app.include_router(public.router)
app.include_router(media_router.router)

@app.get("/")
def root():
    return {"message": "Fitness AI API is running", "docs": "/docs"}