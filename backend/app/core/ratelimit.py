"""Limitation de débit par fenêtre fixe.

Redis en fonctionnement normal ; `AION_REDIS_URL=memory://` garde les compteurs en mémoire
(tests et développement sans Redis, un seul processus).
"""

import time
from collections import defaultdict

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError


class TooManyRequests(AppError):
    status, code, title = 429, "too_many_requests", "Trop de tentatives"


_memory: dict[str, tuple[int, float]] = defaultdict(lambda: (0, 0.0))
_redis = None


def _redis_client():
    global _redis
    if _redis is None:
        import redis.asyncio as redis

        _redis = redis.from_url(get_settings().redis_url)
    return _redis


async def hit(key: str, limit: int, window_seconds: int) -> None:
    """Compte une tentative ; lève TooManyRequests au-delà de `limit` sur la fenêtre."""
    url = get_settings().redis_url
    if url.startswith("memory://"):
        count, reset_at = _memory[key]
        now = time.monotonic()
        if now >= reset_at:
            count, reset_at = 0, now + window_seconds
        count += 1
        _memory[key] = (count, reset_at)
    else:
        client = _redis_client()
        full_key = f"rl:{key}:{int(time.time() // window_seconds)}"
        count = await client.incr(full_key)
        if count == 1:
            await client.expire(full_key, window_seconds)
    if count > limit:
        raise TooManyRequests("Trop de tentatives, réessaie dans quelques minutes")


def reset_memory() -> None:
    _memory.clear()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "inconnu"
