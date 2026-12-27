# backend/AGENTS.md — Python

## Команды

- Установка: `uv sync`
- Тесты: `uv run pytest`
- Линтер: `uv run ruff check .`
- Типы: `uv run mypy .` (если настроен)

## Правила

- Python 3.10+, аннотации типов для всех новых публичных функций.
- Запрещён голый `except:`. Только `except SpecificError:`.
- Запрещены заглушки (`pass`, `TODO`, `NotImplementedError`) в продакшн-коде
  без явного согласования.
- Секреты — только через `os.environ` / `.env` (в `.gitignore`).
- Перед `import X` проверить, что пакет есть в `pyproject.toml` или stdlib.
- Чтение JSON из запроса: `.get()` с дефолтом или явная проверка ключей.
- Не отдавать ORM-объекты напрямую — явная сериализация.

## Skills

- При написании/ревью Python → `python-quality`.
