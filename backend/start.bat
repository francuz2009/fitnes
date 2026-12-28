@echo off
cd /d "%~dp0"
chcp 65001 >nul
echo ==========================================
echo   Запуск Fitness AI Backend + Ollama
echo ==========================================

:: 1. Проверка Ollama
echo [*] Проверка Ollama...
ollama list >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] Ollama не отвечает. Пожалуйста, запустите приложение Ollama из трея Windows.
    pause
    exit
)
echo [+] Ollama работает.

:: 2. Активация виртуального окружения
echo [*] Активация виртуального окружения...
call venv\Scripts\activate.bat

:: 3. Запуск FastAPI сервера (порт 8000 задан явно для надежности)
echo [*] Запуск сервера на http://localhost:8000
echo [*] Документация API: http://localhost:8000/docs
echo [*] База данных: localhost:5432/fitness_app
echo ==========================================

python -m uvicorn app.main:app --reload --reload-dir app --host 0.0.0.0 --port 8000

pause
