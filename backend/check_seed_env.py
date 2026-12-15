# check_seed_env.py
import importlib.util
import sys
from pathlib import Path

print("Python:", sys.version.split()[0])
print("Рабочая папка:", Path.cwd())

# 1. Файл seed-скрипта
seed_path = Path("seed_from_free_exercise_db.py")
print(f"\n1. seed_from_free_exercise_db.py: {'✅ есть' if seed_path.exists() else '🔴 ОТСУТСТВУЕТ'}")

# 2. Глоссарий
glossary_path = Path("app/services/agent/fitness_glossary.py")
print(f"2. fitness_glossary.py: {'✅ есть' if glossary_path.exists() else '🔴 ОТСУТСТВУЕТ'}")

if glossary_path.exists():
    try:
        spec = importlib.util.spec_from_file_location("fg", glossary_path)
        fg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fg)
        print(f"   GLOSSARY: {len(getattr(fg, 'GLOSSARY', {}))} записей")
        print(f"   KNOWN_BAD_TRANSLATIONS: {len(getattr(fg, 'KNOWN_BAD_TRANSLATIONS', {}))} записей")
    except Exception as e:
        print(f"   🔴 Ошибка импорта: {e}")

# 3. Seed импортирует глоссарий
if seed_path.exists():
    text = seed_path.read_text(encoding="utf-8")
    has_import = "fitness_glossary" in text
    has_old_prompt = "Bench Press → Жим лёжа" in text
    print(f"\n3. Seed использует глоссарий: {'✅ да' if has_import else '🔴 нет (старая версия)'}")
    print(f"   Seed содержит новый промпт с примерами: {'✅ да' if has_old_prompt else '🔴 нет'}")

# 4. Ollama
try:
    from urllib.request import urlopen
    import json
    with urlopen("http://localhost:11434/api/tags", timeout=5) as r:
        data = json.loads(r.read().decode())
        models = [m.get("name", "?") for m in data.get("models", [])]
        print(f"\n4. Ollama: ✅ запущен")
        print(f"   Модели: {models[:5]}")
        if not any("qwen2.5:3b" in m for m in models):
            print("   ⚠️  qwen2.5:3b не найдена — `ollama pull qwen2.5:3b`")
except Exception as e:
    print(f"\n4. Ollama: 🔴 недоступен: {e}")

# 5. Интернет до GitHub
try:
    from urllib.request import urlopen
    url = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"
    with urlopen(url, timeout=10) as r:
        raw = r.read()
        import json
        data = json.loads(raw)
        count = len(data) if isinstance(data, list) else len(data.get("exercises", []))
        print(f"\n5. free-exercise-db JSON: ✅ доступен, {count} упражнений")
except Exception as e:
    print(f"\n5. free-exercise-db JSON: 🔴 недоступен: {e}")

# 6. Кэш
cache_path = Path("translations_cache.json")
if cache_path.exists():
    import json
    cache = json.loads(cache_path.read_text(encoding="utf-8"))
    print(f"\n6. Кэш переводов: {len(cache)} записей")
    for k in list(cache.keys())[:3]:
        print(f"   '{k}' → '{cache[k]}'")
else:
    print("\n6. Кэш переводов: нет файла (это нормально после очистки)")