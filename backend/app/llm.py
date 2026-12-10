from ollama import chat
from app.schemas import NotesInsight, WorkoutPlan, WorkoutItem, UserProfile
import json
import re

MAIN_MODEL = "qwen2.5:3b"
FAST_MODEL = "qwen2.5:1.5b"

OPTIONS = {
    "temperature": 0.1,  # Снижаем до минимума для строгого JSON
    "num_ctx": 2048,
    "num_predict": 512,
}

def parse_notes(notes: str) -> NotesInsight:
    if not notes.strip():
        return NotesInsight()
    
    # Упрощенный и строгий промпт для модели 1.5B
    prompt = f"""Проанализируй текст. Верни СТРОГО валидный JSON без markdown-оберток (без ```json).
Текст: "{notes}"
Схема JSON:
{{
  "after_sport_today": true или false,
  "fatigued_areas": ["legs"] или [],
  "pain_areas": [] или ["knee"],
  "recommended_intensity": "low" или "medium" или "high"
}}"""

    response = chat(
        model=FAST_MODEL,
        messages=[{"role": "user", "content": prompt}],
        options=OPTIONS,
    )
    
    try:
        content = response["message"]["content"]
        # Очищаем от возможных markdown-оберток
        content = re.sub(r'^```json\s*', '', content, flags=re.MULTILINE)
        content = re.sub(r'\s*```$', '', content, flags=re.MULTILINE)
        content = content.strip()
        
        data = json.loads(content)
        return NotesInsight(**data)
    except Exception as e:
        print(f"[WARN] Ошибка парсинга notes, используем дефолт: {e}")
        return NotesInsight()


def generate_workout_explanation(profile: UserProfile, exercises: list[dict], intensity: str) -> WorkoutPlan:
    exercises_json = json.dumps(exercises, ensure_ascii=False)
    
    # Строгий промпт для модели 3B
# В функции generate_workout_explanation замените переменную prompt на эту:
    prompt = f"""Ты фитнес-тренер. Сгенерируй СТРОГО валидный JSON без markdown-оберток.
        Профиль: возраст {profile.age}, цель {profile.goal}, тип {profile.workout_type}.
        Интенсивность: {intensity}.

        ДОСТУПНЫЕ УПРАЖНЕНИЯ (ИСПОЛЬЗУЙ ТОЛЬКО ЭТИ exercise_id И name):
        {exercises_json}

        Верни JSON по этой схеме:
        {{
          "title": "Короткое мотивирующее название",
          "summary": "2 предложения о тренировке",
          "intensity": "{intensity}",
          "items": [
            {{
              "exercise_id": <ЧИСЛО, СТРОГО из списка выше>,
              "name": "<ТОЧНОЕ название из списка выше>",
              "sets": <число>,
              "reps": "<строка>",
              "rest_sec": <число>,
              "coach_note": "Короткий совет по технике"
            }}
          ]
        }}
        ВАЖНО: Запрещено придумывать новые exercise_id. Бери их только из предоставленного списка."""
    response = chat(
        model=MAIN_MODEL,
        messages=[{"role": "user", "content": prompt}],
        options=OPTIONS,
    )
    
    try:
        content = response["message"]["content"]
        # Очищаем от markdown
        content = re.sub(r'^```json\s*', '', content, flags=re.MULTILINE)
        content = re.sub(r'\s*```$', '', content, flags=re.MULTILINE)
        content = content.strip()
        
        data = json.loads(content)
        return WorkoutPlan(**data)
        
    except Exception as e:
        print(f"[WARN] Ошибка генерации плана, возвращаем базовый: {e}")
        # Теперь WorkoutItem успешно импортирован и не вызовет ошибку!
        return WorkoutPlan(
            title="Базовая тренировка",
            summary="План подобран по вашим ограничениям.",
            intensity=intensity,
            items=[
                WorkoutItem(
                    exercise_id=ex["exercise_id"],
                    name=ex["name"],
                    sets=ex["sets"],
                    reps=ex["reps"],
                    rest_sec=ex["rest_sec"],
                    coach_note="Следите за техникой выполнения."
                )
                for ex in exercises
            ]
        )