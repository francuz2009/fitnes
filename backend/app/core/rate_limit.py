"""In-memory rate limiting для чувствительных эндпоинтов авторизации.

Осознанное упрощение для пилота (один процесс uvicorn): счётчики живут в
памяти и сбрасываются при рестарте. При переходе на несколько воркеров
хранилище нужно вынести в Redis — интерфейс `RateLimiter.hit` для этого
достаточно.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field


class RateLimitExceeded(Exception):
    """Превышен лимит; `retry_after` — секунды до сброса."""

    def __init__(self, retry_after: int) -> None:
        super().__init__("Слишком много попыток")
        self.retry_after = max(1, retry_after)


@dataclass
class _Bucket:
    hits: list[float] = field(default_factory=list)


class RateLimiter:
    """Скользящее окно: не больше `limit` попыток за `window_seconds`."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self._limit = limit
        self._window = window_seconds
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> None:
        """Регистрирует попытку; бросает RateLimitExceeded при превышении."""
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.setdefault(key, _Bucket())
            cutoff = now - self._window
            bucket.hits = [moment for moment in bucket.hits if moment > cutoff]
            if len(bucket.hits) >= self._limit:
                oldest = bucket.hits[0]
                raise RateLimitExceeded(int(self._window - (now - oldest)) + 1)
            bucket.hits.append(now)

    def reset(self, key: str | None = None) -> None:
        """Снимает лимит (для тестов и после успешного входа)."""
        with self._lock:
            if key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(key, None)


# Лимиты: щедрые для человека, узкие для скрипта подбора.
login_limiter = RateLimiter(limit=10, window_seconds=300)
register_limiter = RateLimiter(limit=5, window_seconds=3600)
email_limiter = RateLimiter(limit=5, window_seconds=3600)
reset_limiter = RateLimiter(limit=10, window_seconds=3600)


def all_limiters() -> tuple[RateLimiter, ...]:
    """Все лимитеры — для сброса в тестах."""
    return (login_limiter, register_limiter, email_limiter, reset_limiter)
