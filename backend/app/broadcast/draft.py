from __future__ import annotations

import json
from typing import Any

from redis import Redis

from app.config import get_settings

DRAFT_TTL_SECONDS = 3600
ACTIVE_LOCK_KEY = "broadcast:active"
ACTIVE_LOCK_TTL = 7200


def _draft_key(manager_user_id: int) -> str:
    return f"broadcast:draft:{manager_user_id}"


def load_draft(manager_user_id: int) -> dict[str, Any] | None:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        raw = redis.get(_draft_key(manager_user_id))
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def save_draft(manager_user_id: int, draft: dict[str, Any]) -> None:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        redis.set(_draft_key(manager_user_id), json.dumps(draft), ex=DRAFT_TTL_SECONDS)


def clear_draft(manager_user_id: int) -> None:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        redis.delete(_draft_key(manager_user_id))


def acquire_active_lock(manager_user_id: int) -> bool:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        return bool(
            redis.set(
                ACTIVE_LOCK_KEY,
                str(manager_user_id),
                nx=True,
                ex=ACTIVE_LOCK_TTL,
            )
        )


def broadcast_in_progress() -> bool:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        return redis.exists(ACTIVE_LOCK_KEY) > 0


def release_active_lock() -> None:
    settings = get_settings()
    with Redis.from_url(settings.redis_url) as redis:
        redis.delete(ACTIVE_LOCK_KEY)