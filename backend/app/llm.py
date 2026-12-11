from ollama import chat
from app.schemas import NotesInsight, WorkoutPlan, WorkoutItem, UserProfile, WeeklyPlanDraft
from app.models import Exercise, ExerciseVariantWeight, User, WeeklyPlan
import json
import re
from datetime import datetime, timedelta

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

def extract_limitations_from_text(notes: str) -> list[str]:
    """
    Извлекает физические ограничения и противопоказания из свободного текста клиента.
    Использует быструю модель 1.5B для экономии ресурсов.
    """
    if not notes or not notes.strip():
        return []
    
    prompt = f"""Ты ассистент фитнес-тренера. Проанализируй текст клиента и извлеки ВСЕ физические ограничения, боли, травмы или противопоказания.
Верни СТРОГО валидный JSON в виде списка строк (тегов). 
Пример: ["боль в левом колене", "избегать жима над головой", "грыжа поясничного отдела"]
Если ограничений нет, верни пустой список [].

Текст клиента: "{notes}"

Ответь ТОЛЬКО JSON-массивом, без markdown-оберток (без ```json)."""
    
    try:
        response = chat(
            model="qwen2.5:1.5b",
            messages=[{"role": "user", "content": prompt}],
            options={
                "temperature": 0.1,  # Минимальная температура для детерминированного JSON
                "num_predict": 256   # Ограничиваем длину ответа
            }
        )
        
        content = response["message"]["content"]
        
        # Очистка от возможных markdown-оберток
        content = re.sub(r'^```json\s*', '', content, flags=re.MULTILINE)
        content = re.sub(r'\s*```$', '', content, flags=re.MULTILINE)
        content = content.strip()
        
        # Парсинг JSON
        limitations = json.loads(content)
        if isinstance(limitations, list):
            return [str(item).strip() for item in limitations if item]
        return []
        
    except Exception as e:
        print(f"[WARN] Ошибка LLM при извлечении ограничений: {e}")
        # В случае ошибки возвращаем пустой список, чтобы не ломать сохранение профиля
        return []

# Хранилище статусов задач для MVP (вместо Celery)
generation_tasks = {}

def get_best_exercises_for_client(client: User, db) -> list[dict]:
    """
    Retrieval-слой: находит лучшие варианты упражнений для конкретного клиента.
    """
    canonicals = db.query(Exercise).filter(Exercise.is_canonical == True).all()
    allowed_variants = []
    limitations = client.extracted_limitations or []

    for canon in canonicals:
        # Получаем все варианты этого канона + сам канон как fallback
        variants = db.query(Exercise).filter(Exercise.canonical_exercise_id == canon.id).all()
        variants.append(canon)
        
        best_variant = None
        max_weight = -1.0

        for variant in variants:
            # 1. Жесткая фильтрация: если есть противопоказание, совпадающее с ограничением клиента -> пропускаем
            if variant.contraindications and any(limit in variant.contraindications for limit in limitations):
                continue
            
            # 2. Подсчет веса для контекста клиента
            current_weight = 0.0
            
            # Вес по уровню подготовки
            if client.fitness_level:
                w_level = db.query(ExerciseVariantWeight).filter_by(
                    variant_id=variant.id, context_key=f"level:{client.fitness_level}"
                ).first()
                if w_level: current_weight += w_level.weight
            
            # Вес по ограничениям (если вариант специально создан под это ограничение)
            for limit in limitations:
                w_lim = db.query(ExerciseVariantWeight).filter_by(
                    variant_id=variant.id, context_key=f"limitation:{limit}"
                ).first()
                if w_lim: current_weight += w_lim.weight

            if current_weight > max_weight:
                max_weight = current_weight
                best_variant = variant

        if best_variant:
            allowed_variants.append({
                "id": best_variant.id,
                "name": best_variant.name,
                "description": best_variant.description,
                "primary_muscles": best_variant.primary_muscles,
                "movement_pattern": best_variant.movement_pattern
            })

    return allowed_variants

def generate_plan_task(client_id: int, task_id: str, db_func):
    """
    Фоновая задача: генерация, валидация и сохранение черновика.
    """
    db = db_func() 
    try:
        generation_tasks[task_id] = {"status": "processing", "progress": "Анализ профиля и Retrieval..."}
        client = db.query(User).filter(User.id == client_id).first()
        
        if not client:
            generation_tasks[task_id] = {"status": "failed", "error": "Клиент не найден"}
            return

        # 1. Retrieval
        allowed_exercises = get_best_exercises_for_client(client, db)
        generation_tasks[task_id] = {"progress": "Генерация плана ИИ-агентом..."}

        # 2. Формирование промпта для LLM
        exercises_json = json.dumps(allowed_exercises, ensure_ascii=False, indent=2)
        prompt = f"""Ты профессиональный фитнес-методист и ИИ-агент. 
Составь недельный план тренировок для клиента.

ПРОФИЛЬ КЛИЕНТА:
- Уровень: {client.fitness_level}
- Тренировок в неделю: {client.weekly_sessions}
- Ограничения (строго избегать): {client.extracted_limitations or 'Нет'}
- Доп. спорт: {client.additional_sport} (интенсивность: {client.additional_sport_intensity})

ДОСТУПНЫЕ УПРАЖНЕНИЯ (ИСПОЛЬЗУЙ ТОЛЬКО ИХ, НЕ ПРИДУМЫВАЙ НОВЫЕ):
{exercises_json}

ТРЕБОВАНИЯ:
1. Количество тренировочных дней должно быть равно {client.weekly_sessions}.
2. Распредели дни по неделе (day_of_week от 1 до 7).
3. Для каждого упражнения укажи его 'id' из списка выше, 'name', 'sets', 'reps', 'intensity_note' и 'rationale' (почему оно выбрано).
4. Если у клиента есть доп. спорт высокой интенсивности, сделай силовые тренировки легкими или разнеси их по дням.

Ответь СТРОГО в формате JSON, соответствующем этой схеме, без markdown-оберток:
{WeeklyPlanDraft.model_json_schema()}
"""
        generation_tasks[task_id] = {"progress": "Ожидание ответа от локальной LLM (это может занять 10-30 сек)..."}

        # 3. Вызов LLM (используем 3B модель для баланса скорости и качества)
        response = chat(
            model="qwen2.5:3b",
            messages=[{"role": "user", "content": prompt}],
            options={
                "temperature": 0.3,
                "num_ctx": 4096, # Ограничиваем контекст для RTX 2050
                "num_predict": 1500
            }
        )
        
        content = response["message"]["content"]
        content = re.sub(r'^```json\s*', '', content, flags=re.MULTILINE)
        content = re.sub(r'\s*```$', '', content, flags=re.MULTILINE).strip()
        
        plan_data = json.loads(content)
        draft = WeeklyPlanDraft(**plan_data)

        # 4. Rule Engine: Финальная проверка
        warnings = []
        limitations = client.extracted_limitations or []
        for day in draft.days:
            for ex in day.exercises:
                # Проверяем, не прокралось ли запрещенное упражнение (на всякий случай)
                ex_obj = db.query(Exercise).filter(Exercise.id == ex.exercise_variant_id).first()
                if ex_obj and ex_obj.contraindications:
                    if any(limit in ex_obj.contraindications for limit in limitations):
                        warnings.append(f"ВНИМАНИЕ: Упражнение '{ex.exercise_name}' может конфликтовать с ограничением клиента.")
        
        draft.warnings = warnings
        generation_tasks[task_id] = {"progress": "Сохранение черновика в базу..."}

        # 5. Сохранение в БД
        today = datetime.utcnow()
        # Определяем начало недели (понедельник)
        start_of_week = today - timedelta(days=today.weekday())
        
        new_plan = WeeklyPlan(
            client_id=client.id,
            trainer_id=client.trainer_id, # Или ID текущего тренера, если запрос от тренера
            week_start_date=start_of_week,
            status="draft_ai",
            plan_data=draft.model_dump(),
            ai_model_version="qwen2.5:3b"
        )
        db.add(new_plan)
        db.commit()

        generation_tasks[task_id] = {
            "status": "completed", 
            "plan_id": new_plan.id,
            "progress": "Готово!"
        }

    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"❌ Ошибка генерации плана:\n{error_details}")
        generation_tasks[task_id] = {
            "status": "failed", 
            "error": f"{type(e).__name__}: {str(e)}"
        }
    finally:
        db.close()