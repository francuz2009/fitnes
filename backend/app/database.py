import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Загружаем переменные из .env файла
load_dotenv()

# Читаем настройки БД из переменных окружения
DB_USER = os.getenv("DB_USER", "fitness_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "fitness123")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "fitness_app")

SQLALCHEMY_DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_db_session():
    """
    Простая функция для получения сессии БД в фоновых задачах.
    В отличие от get_db (которая генератор для Depends), эта функция
    просто возвращает готовую сессию.
    """
    return SessionLocal()