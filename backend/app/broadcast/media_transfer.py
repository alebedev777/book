from __future__ import annotations

import logging
from typing import Any

import httpx

from app.broadcast.telegram_sync import api_call_sync
from app.telegram.bots import client_bot_token, manager_bot_token

logger = logging.getLogger(__name__)

_METHOD_BY_KIND = {
    "photo": "sendPhoto",
    "video": "sendVideo",
    "document": "sendDocument",
    "audio": "sendAudio",
    "voice": "sendVoice",
}

_FIELD_BY_KIND = {
    "photo": "photo",
    "video": "video",
    "document": "document",
    "audio": "audio",
    "voice": "voice",
}


def _download_manager_file(file_id: str) -> tuple[bytes, str] | None:
    mgr = manager_bot_token()
    if not mgr:
        return None
    meta = api_call_sync("getFile", {"file_id": file_id}, token=mgr)
    if not meta.get("ok"):
        logger.warning("getFile failed: %s", meta.get("description"))
        return None
    path = (meta.get("result") or {}).get("file_path")
    if not path:
        return None
    url = f"https://api.telegram.org/file/bot{mgr}/{path}"
    try:
        with httpx.Client(timeout=120) as client:
            response = client.get(url)
            response.raise_for_status()
    except httpx.HTTPError:
        logger.exception("download manager file failed")
        return None
    name = path.rsplit("/", 1)[-1] if "/" in path else "file.bin"
    return response.content, name


def _extract_file_id(body: dict, kind: str) -> str | None:
    result = body.get("result") or {}
    if kind == "photo":
        photos = result.get("photo") or []
        return photos[-1]["file_id"] if photos else None
    key = _FIELD_BY_KIND.get(kind)
    if not key:
        return None
    item = result.get(key)
    if isinstance(item, dict):
        return item.get("file_id")
    return None


def transfer_content_media_to_client(
    content: dict[str, Any],
    *,
    manager_chat_id: int,
    manager_thread_id: int | None,
) -> dict[str, Any]:
    """Manager-bot file_ids are not valid on the client bot; re-upload once."""
    media = content.get("media")
    if not media or not media.get("file_id"):
        return content
    client = client_bot_token()
    if not client:
        return content

    kind = media.get("kind")
    file_id = media.get("file_id")
    if kind not in _METHOD_BY_KIND or not file_id:
        return content

    downloaded = _download_manager_file(str(file_id))
    if downloaded is None:
        return content
    data_bytes, filename = downloaded
    method = _METHOD_BY_KIND[kind]
    field = _FIELD_BY_KIND[kind]

    url = f"https://api.telegram.org/bot{client}/{method}"
    payload: dict[str, str] = {"chat_id": str(manager_chat_id)}
    if manager_thread_id is not None:
        payload["message_thread_id"] = str(manager_thread_id)
    files = {field: (filename, data_bytes, "application/octet-stream")}
    try:
        with httpx.Client(timeout=120) as http:
            response = http.post(url, data=payload, files=files)
            body = response.json()
    except Exception:
        logger.exception("client re-upload for broadcast failed")
        return content
    if not isinstance(body, dict) or not body.get("ok"):
        logger.warning("client re-upload failed: %s", body)
        return content
    new_id = _extract_file_id(body, kind)
    if not new_id:
        return content
    result = dict(content)
    result["media"] = {"kind": kind, "file_id": new_id}
    transfer_msg = (body.get("result") or {}).get("message_id")
    if transfer_msg:
        api_call_sync(
            "deleteMessage",
            {"chat_id": manager_chat_id, "message_id": transfer_msg},
            token=client,
        )
    return result