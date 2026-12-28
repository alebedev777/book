"""Один клиент — один форум-топик в супергруппе админов.

Идентичность — строка ClientThread. Если топик удалили, обновляем ту же строку.
В супергруппу пишем только с message_thread_id. Сообщение, севшее в General, удаляем
и пересоздаём топик. Ответ клиенту шлёт тот же бот.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.telegram.notify import DeliverResult, deliver, deliver_file, send_text, thread_missing
from app.models import ClientThread, User
from app.support.thread_payload import is_from_bot, payload_from_message
from app.support.thread_store import (
    chat_id,
    edit_forum_topic,
    get_active,
    get_by_thread_id,
    get_or_create,
    recreate,
    user_from_row,
)
from app.support.thread_topic import (
    GENERAL_TOPIC_ID,
    IDEA_ICON,
    MARK_PROBLEM,
    MARK_SUGGESTION,
    SUPPORT_ICON,
    action_mark,
    fallback_mark,
    topic_icon,
    topic_name,
    topic_title,
)
from app.messaging.constants import SUPPORT_STUB

logger = logging.getLogger(__name__)

STUB_TEXT = SUPPORT_STUB


class ThreadError(Exception):
    pass


async def _send_in_topic(
    session: AsyncSession,
    user_id: int,
    user: dict | None,
    send: Callable[[int], Awaitable[DeliverResult]],
    *,
    problem: bool = False,
    suggestion: bool = False,
) -> bool:
    row = await get_or_create(session, user_id, user, problem=problem, suggestion=suggestion)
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
        user or user_from_row(row),
        failed_thread_id=used,
        problem=problem,
        suggestion=suggestion,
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
    *,
    problem: bool = False,
    suggestion: bool = False,
) -> bool:
    chat = chat_id()
    if not chat:
        return False

    async def send(thread_id: int) -> DeliverResult:
        return await deliver(method, chat, payload, thread_id=thread_id)

    return await _send_in_topic(
        session, user_id, user, send, problem=problem, suggestion=suggestion
    )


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
    problem: bool = False,
    suggestion: bool = False,
) -> bool:
    chat = chat_id()
    if not chat:
        return False

    async def send(thread_id: int) -> DeliverResult:
        return await deliver_file(
            method,
            chat_id=chat,
            field=field,
            filename=filename,
            content=content,
            mime=mime,
            extra=extra,
            thread_id=thread_id,
        )

    return await _send_in_topic(
        session, user_id, user, send, problem=problem, suggestion=suggestion
    )


async def notify_client_stub(telegram_user_id: int) -> bool:
    try:
        await send_text(telegram_user_id=telegram_user_id, text=STUB_TEXT)
    except Exception:
        logger.exception("support stub failed user=%s", telegram_user_id)
        return False
    return True


async def mark_support_pending(session: AsyncSession, telegram_user_id: int, user: dict) -> None:
    from app.characters.service import upsert_user

    profile = dict(user or {})
    profile["id"] = telegram_user_id
    row = await upsert_user(session, profile)
    row.support_pending = True
    await session.commit()


async def open_support(session: AsyncSession, telegram_user_id: int, user: dict) -> None:
    if not chat_id():
        raise ThreadError("chat_missing")
    await mark_support_pending(session, telegram_user_id, user)
    if not await notify_client_stub(telegram_user_id):
        raise ThreadError("stub_failed")


async def sync_topic_icons(session: AsyncSession) -> None:
    chat = chat_id()
    if not chat:
        return
    result = await session.execute(select(ClientThread).where(ClientThread.is_active.is_(True)))
    for row in result.scalars():
        mark = fallback_mark(
            topic_mark=row.topic_mark,
            reported_problem=row.reported_problem,
            sent_suggestion=row.sent_suggestion,
        )
        if mark is None:
            continue
        name = topic_title(user_from_row(row), row.telegram_user_id)
        edited, description = await edit_forum_topic(chat, row.thread_id, name, icon=topic_icon(mark))
        if edited:
            row.topic_mark = mark
        elif thread_missing({"description": description}):
            row.is_active = False
            logger.warning("client topic is gone user=%s thread=%s", row.telegram_user_id, row.thread_id)
    await session.commit()


async def deliver_suggestion(
    session: AsyncSession,
    telegram_user_id: int,
    user: dict,
    text: str,
    voice: tuple[bytes, str, str] | None,
) -> None:
    if not chat_id():
        return
    label = f"Предложение:\n{text}" if text else "Предложение: голосовое сообщение"
    posted = await send_to_topic(
        session,
        telegram_user_id,
        "sendMessage",
        {"text": label},
        user=user,
        suggestion=True,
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
            suggestion=True,
        )
        if not voiced:
            logger.error("suggestion voice failed user=%s", telegram_user_id)


async def relay_client_message(session: AsyncSession, message: dict) -> None:
    from_user = message.get("from") or {}
    user_id = from_user.get("id")
    if not user_id or from_user.get("is_bot"):
        return
    text_value = (message.get("text") or "").strip()
    caption = (message.get("caption") or "").strip()
    if text_value.startswith("/") or caption.startswith("/"):
        return
    if not chat_id():
        return
    packed = payload_from_message(message)
    if not packed:
        return
    user_id = int(user_id)
    account = await session.get(User, user_id)
    pending = bool(account is not None and account.support_pending)
    active = await get_active(session, user_id)
    if active is None and not pending:
        return
    method, payload = packed
    ok = await send_to_topic(session, user_id, method, payload, user=from_user, problem=pending)
    if not ok:
        logger.error("client -> topic failed user_id=%s", user_id)
        return
    if pending:
        account = await session.get(User, user_id)
        if account is not None and account.support_pending:
            account.support_pending = False
            await session.commit()


async def relay_manager_message(session: AsyncSession, message: dict, chat: int) -> None:
    if chat != chat_id():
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


__all__ = [
    "GENERAL_TOPIC_ID",
    "IDEA_ICON",
    "MARK_PROBLEM",
    "MARK_SUGGESTION",
    "SUPPORT_ICON",
    "ThreadError",
    "action_mark",
    "deliver_suggestion",
    "fallback_mark",
    "get_by_thread_id",
    "is_from_bot",
    "open_support",
    "payload_from_message",
    "relay_client_message",
    "relay_manager_message",
    "send_to_topic",
    "sync_topic_icons",
    "topic_icon",
    "topic_name",
    "topic_title",
]
