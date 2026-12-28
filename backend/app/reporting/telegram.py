import logging

import httpx

from app.reporting.manager_chat import manager_chat_id
from app.telegram.bots import manager_bot_token

logger = logging.getLogger(__name__)


def send_manager_message_sync(*, text: str, thread_id: int | None = None) -> bool:
    chat = manager_chat_id()
    if not chat:
        return False
    token = manager_bot_token()
    if not token:
        logger.warning("manager digest skipped: manager_bot_token_missing")
        return False
    body: dict = {"chat_id": chat, "text": text}
    if thread_id is not None:
        body["message_thread_id"] = thread_id
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(url, json=body)
            payload = response.json()
            if not response.is_success:
                logger.error(
                    "manager telegram send failed: %s %s",
                    response.status_code,
                    payload.get("description") if isinstance(payload, dict) else response.text,
                )
                return False
    except Exception:
        logger.exception("manager telegram send failed")
        return False
    return bool(payload.get("ok"))


def send_manager_photo_sync(
    *,
    image_bytes: bytes,
    caption: str | None = None,
    thread_id: int | None = None,
) -> bool:
    chat = manager_chat_id()
    if not chat:
        return False
    token = manager_bot_token()
    if not token:
        logger.warning("manager photo skipped: manager_bot_token_missing")
        return False
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    data: dict = {"chat_id": str(chat)}
    if caption:
        data["caption"] = caption[:1024]
    if thread_id is not None:
        data["message_thread_id"] = str(thread_id)
    files = {"photo": ("movement.png", image_bytes, "image/png")}
    try:
        with httpx.Client(timeout=60) as client:
            response = client.post(url, data=data, files=files)
            try:
                payload = response.json()
            except Exception:
                payload = {}
            if not response.is_success:
                logger.error(
                    "manager telegram photo failed: %s %s",
                    response.status_code,
                    payload.get("description") if isinstance(payload, dict) else response.text,
                )
                return False
    except Exception:
        logger.exception("manager telegram photo failed")
        return False
    return bool(isinstance(payload, dict) and payload.get("ok"))