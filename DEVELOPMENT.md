# Локальная разработка

## Инструменты

- Python 3.12+, `uv` и `make` для backend и общей проверки.
- Node.js 24+ и npm для frontend. Текущий lock-файл проекта — `frontend/package-lock.json`.

После установки инструментов подготовьте зависимости в своей локальной среде.
Первичная установка может обращаться к реестрам пакетов.

```bash
cd backend
uv sync
cd ../frontend
npm ci
```

`uv sync` создаёт `backend/uv.lock`, если его ещё нет. Перед фиксацией
проверьте разрешённые версии. Версии backend перенесены из `requirements.txt`.
Для последующих установок с готовым lock-файлом используйте `uv sync --locked`.

## Проверки

Из корня репозитория запустите `make verify`. Отдельные блоки доступны через
`make backend` и `make frontend`. Без `make` используйте
`python3 scripts/verify.py all` или передайте `backend` либо `frontend`.
Проверка использует установленные зависимости и не запускает установку.

Frontend проверяет ESLint, TypeScript и тесты встроенным раннером Node.js.
Backend проверяет Ruff и pytest. Для запуска отдельной проверки используйте
соответствующую команду из `scripts/verify.py`.
