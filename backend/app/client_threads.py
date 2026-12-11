"""Один клиент — один форум-топик в супергруппе админов.

Идентичность — строка ClientThread. Если топик удалили, обновляем ту же строку.
В супергруппу пишем только с message_thread_id. Сообщение, севшее в General, удаляем
и пересоздаём топик. Ответ клиенту шлёт тот же бот.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot_notify import DeliverResult, api_call, deliver, deliver_file, send_text
from app.config import get_settings
from app.models import ClientThread

logger = logging.getLogger(__name__)

GENERAL_TOPIC_ID = 1
STUB_TEXT = "Напишите, чем можем помочь."
SUPPORT_NOTE = "Клиент открыл поддержку."


class ThreadError(Exception):
    pass


def topic_name(user: dict, user_id: int) -> str:
    username = str(user.get("username") or "").strip().lstrip("@")
    if username and re.fullmatch(r"[A-Za-z0-9_]{1,32}", username):
        return f"@{username}"
    first = str(user.get("first_name") or "").strip()
    last = str(user.get("last_name") or "").strip()
    parts = [part for part in (first, last) if part]
    if parts:
        return " ".join(parts)[:128]
    return f"user_{user_id}"


def is_from_bot(message: dict) -> bool:
    if (message.get("from") or {}).get("is_bot"):
        return True
    origin = message.get("forward_origin") or {}
    if origin.get("type") == "user" and (origin.get("sender_user") or {}).get("is_bot"):
        return True
    if (message.get("forward_from") or {}).get("is_bot"):
        return True
    return False


def payload_from_message(message: dict) -> tuple[str, dict] | None:
    caption = message.get("caption") or ""
    if message.get("document"):
        payload: dict = {"document": message["document"]["file_id"]}
        if caption:
            payload["caption"] = caption
        return "sendDocument", payload
    photos = message.get("photo") or []
    if photos:
        payload = {"photo": photos[-1]["file_id"]}
        if caption:
            payload["caption"] = caption
        return "sendPhoto", payload
    if message.get("video"):
        payload = {"video": message["video"]["file_id"]}
        if caption:
            payload["caption"] = caption
        return "sendVideo", payload
    if message.get("audio"):
        payload = {"audio": message["audio"]["file_id"]}
        if caption:
            payload["caption"] = caption
        return "sendAudio", payload
    if message.get("voice"):
        return "sendVoice", {"voice": message["voice"]["file_id"]}
    text_value = message.get("text") or caption
    if not text_value:
        return None
    return "sendMessage", {"text": text_value}


def _chat_id() -> int:
    return int(get_settings().feedback_chat_id or 0)


def _clip(value: object, limit: int) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    if not cleaned:
        return None
    return cleaned[:limit]


def _copy_names(row: ClientThread, user: dict) -> None:
    username = _clip(user.get("username"), 64)
    first_name = _clip(user.get("first_name"), 128)
    last_name = _clip(user.get("last_name"), 128)
    if username:
        row.username = username.lstrip("@")
    if first_name:
        row.first_name = first_name
    if last_name:
        row.last_name = last_name


def _user_from_row(row: ClientThread) -> dict:
    return {
        "id": row.telegram_user_id,
        "username": row.username,
        "first_name": row.first_name,
        "last_name": row.last_name,
    }


async def _lock_user(session: AsyncSession, user_id: int) -> None:
    await session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"),
        {"key": int(user_id)},
    )


async def _get_by_user_id(session: AsyncSession, user_id: int) -> ClientThread | None:
    result = await session.execute(select(ClientThread).where(ClientThread.telegram_user_id == user_id))
    return result.scalar_one_or_none()


async def _get_active(session: AsyncSession, user_id: int) -> ClientThread | None:
    result = await session.execute(
        select(ClientThread).where(
            ClientThread.telegram_user_id == user_id,
            ClientThread.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none()


async def get_by_thread_id(session: AsyncSession, thread_id: int) -> ClientThread | None:
    result = await session.execute(select(ClientThread).where(ClientThread.thread_id == thread_id))
    return result.scalar_one_or_none()


async def create_forum_topic(chat_id: int, name: str) -> int | None:
    body = await api_call("createForumTopic", {"chat_id": chat_id, "name": name[:128]})
    if not body.get("ok"):
        logger.error("createForumTopic failed: %s", body.get("description"))
        return None
    thread_id = (body.get("result") or {}).get("message_thread_id")
    if not thread_id:
        return None
    unpin = await api_call(
        "unpinAllForumTopicMessages",
        {"chat_id": chat_id, "message_thread_id": thread_id},
    )
    if not unpin.get("ok"):
        logger.warning("unpin forum topic failed: %s", unpin.get("description"))
    return int(thread_id)


async def _save_row(session: AsyncSession, row: ClientThread, user: dict) -> ClientThread | None:
    thread_id = row.thread_id
    user_id = row.telegram_user_id
    try:
        await session.commit()
        return row
    except IntegrityError:
        await session.rollback()

    saved = await _get_by_user_id(session, user_id)
    if saved is None:
        logger.error("client thread missing after conflict user=%s", user_id)
        return None
    if saved.is_active and saved.thread_id != thread_id:
        await session.commit()
        return saved
    saved.thread_id = thread_id
    saved.is_active = True
    _copy_names(saved, user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        logger.exception("client thread update failed user=%s", user_id)
        return None
    return saved


async def get_or_create(session: AsyncSession, user_id: int, user: dict | None = None) -> ClientThread | None:
    user = user or {}
    chat_id = _chat_id()
    if not chat_id:
        return None

    existing = await _get_active(session, user_id)
    if existing is not None:
        await session.commit()
        return existing

    await _lock_user(session, user_id)
    existing = await _get_by_user_id(session, user_id)
    if existing is not None and existing.is_active:
        await session.commit()
        return existing

    thread_id = await create_forum_topic(chat_id, topic_name(user, user_id))
    if thread_id is None:
        await session.rollback()
        return None

    if existing is not None:
        existing.thread_id = thread_id
        existing.is_active = True
        _copy_names(existing, user)
        row = existing
    else:
        row = ClientThread(
            telegram_user_id=user_id,
            thread_id=thread_id,
            username=_clip(user.get("username"), 64),
            first_name=_clip(user.get("first_name"), 128),
            last_name=_clip(user.get("last_name"), 128),
            is_active=True,
        )
        if row.username:
            row.username = row.username.lstrip("@")
        session.add(row)
    return await _save_row(session, row, user)


async def recreate(
    session: AsyncSession,
    user_id: int,
    user: dict | None,
    *,
    failed_thread_id: int,
) -> ClientThread | None:
    chat_id = _chat_id()
    if not chat_id:
        return None
    await _lock_user(session, user_id)
    row = await _get_by_user_id(session, user_id)
    if row is not None and row.is_active and row.thread_id != failed_thread_id:
        await session.commit()
        return row

    profile = user or (_user_from_row(row) if row is not None else {"id": user_id})
    thread_id = await create_forum_topic(chat_id, topic_name(profile, user_id))
    if thread_id is None:
        await session.rollback()
        return None

    if row is None:
        row = ClientThread(
            telegram_user_id=user_id,
            thread_id=thread_id,
            is_active=True,
        )
        session.add(row)
    else:
        row.thread_id = thread_id
        row.is_active = True
    _copy_names(row, profile)
    return await _save_row(session, row, profile)


async def _send_in_topic(
    session: AsyncSession,
    user_id: int,
    user: dict | None,
    send: Callable[[int], Awaitable[DeliverResult]],
) -> bool:
    row = await get_or_create(session, user_id, user)
    if row is None:
        return False
    used = row.thread_id
    result = await send(used)
    if result.ok:
        return True
    if not result.thread_dead:
        return False
    fresh = await recreate(
        session,
        user_id,
        user or _user_from_row(row),
        failed_thread_id=used,
    )
    if fresh is None:
        return False
    retry = await send(fresh.thread_id)
    return retry.ok


async def send_to_topic(
    session: AsyncSession,
    user_id: int,
    method: str,
    payload: dict,
    user: dict | None = None,
) -> bool:
    chat_id = _chat_id()
    if not chat_id:
        return False

    async def send(thread_id: int) -> DeliverResult:
        return await deliver(method, chat_id, payload, thread_id=thread_id)

    return await _send_in_topic(session, user_id, user, send)


async def send_file_to_topic(
    session: AsyncSession,
    user_id: int,
    *,
    method: str,
    field: str,
    filename: str,
    content: bytes,
    mime: str,
    extra: dict | None = None,
    user: dict | None = None,
) -> bool:
    chat_id = _chat_id()
    if not chat_id:
        return False

    async def send(thread_id: int) -> DeliverResult:
        return await deliver_file(
            method,
            chat_id=chat_id,
            field=field,
            filename=filename,
            content=content,
            mime=mime,
            extra=extra,
            thread_id=thread_id,
        )

    return await _send_in_topic(session, user_id, user, send)


async def notify_client_stub(telegram_user_id: int) -> bool:
    try:
        await send_text(telegram_user_id=telegram_user_id, text=STUB_TEXT)
    except Exception:
        logger.exception("support stub failed user=%s", telegram_user_id)
        return False
    return True


async def open_support(session: AsyncSession, telegram_user_id: int, user: dict) -> None:
    if not _chat_id():
        raise ThreadError("chat_missing")
    posted = await send_to_topic(
        session,
        telegram_user_id,
        "sendMessage",
        {"text": SUPPORT_NOTE},
        user=user,
    )
    if not posted:
        raise ThreadError("topic_failed")
    if not await notify_client_stub(telegram_user_id):
        raise ThreadError("stub_failed")


async def deliver_suggestion(
    session: AsyncSession,
    telegram_user_id: int,
    user: dict,
    text: str,
    voice: tuple[bytes, str, str] | None,
) -> None:
    if not _chat_id():
        return
    label = f"Предложение:\n{text}" if text else "Предложение: голосовое сообщение"
    posted = await send_to_topic(
        session,
        telegram_user_id,
        "sendMessage",
        {"text": label},
        user=user,
    )
    if not posted:
        logger.error("suggestion topic failed user=%s", telegram_user_id)
        return
    if voice is not None:
        audio_bytes, filename, mime = voice
        voiced = await send_file_to_topic(
            session,
            telegram_user_id,
            method="sendAudio",
            field="audio",
            filename=filename,
            content=audio_bytes,
            mime=mime or "application/octet-stream",
            user=user,
        )
        if not voiced:
            logger.error("suggestion voice failed user=%s", telegram_user_id)
    await notify_client_stub(telegram_user_id)


async def relay_client_message(session: AsyncSession, message: dict) -> None:
    from_user = message.get("from") or {}
    user_id = from_user.get("id")
    if not user_id or from_user.get("is_bot"):
        return
    text_value = (message.get("text") or "").strip()
    caption = (message.get("caption") or "").strip()
    if text_value.startswith("/") or caption.startswith("/"):
        return
    if not _chat_id():
        return
    packed = payload_from_message(message)
    if not packed:
        return
    method, payload = packed
    ok = await send_to_topic(session, int(user_id), method, payload, user=from_user)
    if not ok:
        logger.error("client -> topic failed user_id=%s", user_id)


async def relay_manager_message(session: AsyncSession, message: dict, chat_id: int) -> None:
    if chat_id != _chat_id():
        return
    thread_id = message.get("message_thread_id")
    if not thread_id or int(thread_id) == GENERAL_TOPIC_ID:
        return
    body = (message.get("text") or message.get("caption") or "").strip()
    if body.startswith("/"):
        return
    if is_from_bot(message):
        return
    row = await get_by_thread_id(session, int(thread_id))
    await session.commit()
    if row is None:
        logger.warning("no ClientThread for thread_id=%s", thread_id)
        return
    packed = payload_from_message(message)
    if not packed:
        return
    method, payload = packed
    result = await deliver(method, row.telegram_user_id, payload)
    if not result.ok:
        logger.error(
            "manager -> client failed user_id=%s thread_id=%s",
            row.telegram_user_id,
            thread_id,
        )
