from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from app.broadcast.rate_limit import is_rate_limited, sleep_retry_after
from app.telegram.bots import client_bot_token, manager_bot_token

logger = logging.getLogger(__name__)

MAX_SEND_RETRIES = 8


@dataclass
class SendOutcome:
    ok: bool
    blocked: bool = False
    error: str | None = None


def api_call_sync(method: str, payload: dict[str, Any], *, token: str, timeout: float = 60) -> dict:
    if not token:
        return {"ok": False, "description": "bot_token_missing"}
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, json=payload)
    except httpx.HTTPError as exc:
        logger.warning("telegram %s network error: %s", method, exc)
        return {"ok": False, "description": "network"}
    try:
        body = response.json()
    except Exception:
        return {"ok": False, "description": "bad telegram response"}
    if not isinstance(body, dict):
        return {"ok": False, "description": "bad telegram response"}
    return body


def is_blocked_error(body: dict) -> bool:
    code = body.get("error_code")
    description = str(body.get("description") or "").lower()
    if code == 403:
        return True
    markers = (
        "bot was blocked",
        "user is deactivated",
        "chat not found",
        "peer_id_invalid",
    )
    return any(marker in description for marker in markers)


def send_to_chat_sync(
    method: str,
    payload: dict[str, Any],
    *,
    limiter,
) -> SendOutcome:
    token = client_bot_token()
    for attempt in range(MAX_SEND_RETRIES):
        limiter.acquire()
        body = api_call_sync(method, payload, token=token)
        if body.get("ok"):
            return SendOutcome(ok=True)
        if is_blocked_error(body):
            return SendOutcome(ok=False, blocked=True, error=str(body.get("description") or "blocked"))
        if is_rate_limited(body) and attempt < MAX_SEND_RETRIES - 1:
            sleep_retry_after(body)
            continue
        return SendOutcome(ok=False, error=str(body.get("description") or "send_failed"))
    return SendOutcome(ok=False, error="max_retries")


def edit_message_sync(
    *,
    chat_id: int,
    message_id: int,
    text: str,
    thread_id: int | None = None,
) -> bool:
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
    }
    if thread_id is not None:
        payload["message_thread_id"] = thread_id
    body = api_call_sync("editMessageText", payload, token=manager_bot_token())
    return bool(body.get("ok"))