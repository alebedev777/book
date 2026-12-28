from __future__ import annotations

from app.config import get_settings


def client_bot_token() -> str:
    return get_settings().bot_token


def manager_bot_token() -> str:
    return get_settings().manager_bot_token