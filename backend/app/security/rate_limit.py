"""Rate limiting de ventana fija sobre Redis, con respaldo en memoria para pruebas."""

import logging
import threading
import time

from app.core.config import get_settings
from app.core.errors import RateLimitError

logger = logging.getLogger("vence360.ratelimit")


class _MemoryLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, tuple[int, float]] = {}

    def hit(self, key: str, window: int) -> int:
        now = time.time()
        with self._lock:
            count, reset = self._hits.get(key, (0, now + window))
            if now >= reset:
                count, reset = 0, now + window
            count += 1
            self._hits[key] = (count, reset)
            return count

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


memory_limiter = _MemoryLimiter()
_redis_client = None


def _redis():
    global _redis_client
    if _redis_client is None:
        import redis

        _redis_client = redis.Redis.from_url(get_settings().redis_url, socket_timeout=0.5)
    return _redis_client


def check_rate_limit(key: str, limit: int, window_seconds: int = 60) -> None:
    s = get_settings()
    if s.rate_limit_backend == "memory":
        count = memory_limiter.hit(key, window_seconds)
    else:
        try:
            bucket = f"rl:{key}:{int(time.time() // window_seconds)}"
            pipe = _redis().pipeline()
            pipe.incr(bucket)
            pipe.expire(bucket, window_seconds)
            count = pipe.execute()[0]
        except Exception:  # Redis caído: no bloquear el login, pero dejar registro
            logger.warning("Rate limit sin Redis; se usa memoria local")
            count = memory_limiter.hit(key, window_seconds)
    if count > limit:
        raise RateLimitError("Demasiadas solicitudes. Intenta de nuevo en un minuto.")
