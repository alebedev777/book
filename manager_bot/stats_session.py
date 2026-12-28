from __future__ import annotations

import json
from typing import Any

from redis import Redis

from app.config import get_settings

SESSION_TTL_SECONDS = 3600

AWAIT_ORDER = "await_order"
AWAIT_USER = "await_user"
INPUT_STEPS = frozenset({AWAIT_ORDER, AWAIT_USER})


def _key(manager_user_id: int) -> str:
    return f"stats:session:{manager_user_id}"


def load_session(manager_user_id: int) -> dict[str, Any] | None:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        raw = redis.get(_key(manager_user_id))
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def save_session(manager_user_id: int, session: dict[str, Any]) -> None:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        redis.set(_key(manager_user_id), json.dumps(session), ex=SESSION_TTL_SECONDS)


def clear_session(manager_user_id: int) -> None:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        redis.delete(_key(manager_user_id))