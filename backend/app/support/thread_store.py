import logging

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.telegram.notify import api_call, thread_missing
from app.config import get_settings
from app.models import ClientThread
from app.text import clip_text
from app.support.thread_topic import TOPIC_NAME_LIMIT, action_mark, fallback_mark, topic_icon, topic_title

logger = logging.getLogger(__name__)


def chat_id() -> int:
    return int(get_settings().feedback_chat_id or 0)


def copy_names(row: ClientThread, user: dict) -> None:
    username = clip_text(user.get("username"), 64)
    first_name = clip_text(user.get("first_name"), 128)
    last_name = clip_text(user.get("last_name"), 128)
    if username:
        row.username = username.lstrip("@")
    if first_name:
        row.first_name = first_name
    if last_name:
        row.last_name = last_name


def user_from_row(row: ClientThread) -> dict:
    return {
        "id": row.telegram_user_id,
        "username": row.username,
        "first_name": row.first_name,
        "last_name": row.last_name,
    }


async def lock_user(session: AsyncSession, user_id: int) -> None:
    await session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"),
        {"key": int(user_id)},
    )


async def get_by_user_id(session: AsyncSession, user_id: int) -> ClientThread | None:
    result = await session.execute(select(ClientThread).where(ClientThread.telegram_user_id == user_id))
    return result.scalar_one_or_none()


async def get_active(session: AsyncSession, user_id: int) -> ClientThread | None:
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


async def create_forum_topic(chat: int, name: str, *, icon: str | None = None) -> int | None:
    payload: dict = {"chat_id": chat, "name": name[:TOPIC_NAME_LIMIT]}
    if icon:
        payload["icon_custom_emoji_id"] = icon
    body = await api_call("createForumTopic", payload)
    if not body.get("ok"):
        logger.error("createForumTopic failed: %s", body.get("description"))
        return None
    thread_id = (body.get("result") or {}).get("message_thread_id")
    if not thread_id:
        return None
    unpin = await api_call(
        "unpinAllForumTopicMessages",
        {"chat_id": chat, "message_thread_id": thread_id},
    )
    if not unpin.get("ok"):
        logger.warning("unpin forum topic failed: %s", unpin.get("description"))
    return int(thread_id)


async def edit_forum_topic(
    chat: int,
    thread_id: int,
    name: str,
    *,
    icon: str | None = None,
) -> tuple[bool, str]:
    payload: dict = {
        "chat_id": chat,
        "message_thread_id": thread_id,
        "name": name[:TOPIC_NAME_LIMIT],
    }
    if icon:
        payload["icon_custom_emoji_id"] = icon
    body = await api_call("editForumTopic", payload)
    if not body.get("ok"):
        description = str(body.get("description") or "")
        if thread_missing({"description": description}):
            logger.warning("editForumTopic missed: %s", description)
        else:
            logger.error("editForumTopic failed: %s", description)
        return False, description
    return True, ""


def flags(row: ClientThread | None, *, problem: bool, suggestion: bool) -> tuple[bool, bool, str | None]:
    next_problem = bool(row and row.reported_problem) or problem
    next_suggestion = bool(row and row.sent_suggestion) or suggestion
    fresh = action_mark(problem=problem, suggestion=suggestion)
    mark = fresh or fallback_mark(
        topic_mark=row.topic_mark if row is not None else None,
        reported_problem=next_problem,
        sent_suggestion=next_suggestion,
    )
    return next_problem, next_suggestion, mark


async def refresh_title(
    session: AsyncSession,
    row: ClientThread,
    user: dict,
    *,
    problem: bool,
    suggestion: bool,
) -> ClientThread:
    next_problem, next_suggestion, mark = flags(row, problem=problem, suggestion=suggestion)
    if (
        next_problem == row.reported_problem
        and next_suggestion == row.sent_suggestion
        and mark == row.topic_mark
    ):
        await session.commit()
        return row
    profile = user or user_from_row(row)
    name = topic_title(profile, row.telegram_user_id)
    edited, _description = await edit_forum_topic(chat_id(), row.thread_id, name, icon=topic_icon(mark))
    if edited:
        row.reported_problem = next_problem
        row.sent_suggestion = next_suggestion
        row.topic_mark = mark
        copy_names(row, profile)
    await session.commit()
    return row


async def save_row(session: AsyncSession, row: ClientThread, user: dict) -> ClientThread | None:
    thread_id = row.thread_id
    user_id = row.telegram_user_id
    reported_problem = row.reported_problem
    sent_suggestion = row.sent_suggestion
    topic_mark = row.topic_mark
    try:
        await session.commit()
        return row
    except IntegrityError:
        await session.rollback()

    saved = await get_by_user_id(session, user_id)
    if saved is None:
        logger.error("client thread missing after conflict user=%s", user_id)
        return None
    if saved.is_active and saved.thread_id != thread_id:
        await session.commit()
        return saved
    saved.thread_id = thread_id
    saved.is_active = True
    saved.reported_problem = reported_problem
    saved.sent_suggestion = sent_suggestion
    saved.topic_mark = topic_mark
    copy_names(saved, user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        logger.exception("client thread update failed user=%s", user_id)
        return None
    return saved


async def get_or_create(
    session: AsyncSession,
    user_id: int,
    user: dict | None = None,
    *,
    problem: bool = False,
    suggestion: bool = False,
) -> ClientThread | None:
    user = user or {}
    chat = chat_id()
    if not chat:
        return None

    if not problem and not suggestion:
        existing = await get_active(session, user_id)
        if existing is not None:
            await session.commit()
            return existing
        return None

    await lock_user(session, user_id)
    existing = await get_by_user_id(session, user_id)
    if existing is not None and existing.is_active:
        if problem or suggestion:
            return await refresh_title(
                session, existing, user, problem=problem, suggestion=suggestion
            )
        await session.commit()
        return existing

    next_problem, next_suggestion, mark = flags(existing, problem=problem, suggestion=suggestion)
    thread_id = await create_forum_topic(
        chat,
        topic_title(user, user_id),
        icon=topic_icon(mark),
    )
    if thread_id is None:
        await session.rollback()
        return None

    if existing is not None:
        existing.thread_id = thread_id
        existing.is_active = True
        copy_names(existing, user)
        row = existing
    else:
        row = ClientThread(
            telegram_user_id=user_id,
            thread_id=thread_id,
            username=clip_text(user.get("username"), 64),
            first_name=clip_text(user.get("first_name"), 128),
            last_name=clip_text(user.get("last_name"), 128),
            is_active=True,
        )
        if row.username:
            row.username = row.username.lstrip("@")
        session.add(row)
    row.reported_problem = next_problem
    row.sent_suggestion = next_suggestion
    row.topic_mark = mark
    return await save_row(session, row, user)


async def recreate(
    session: AsyncSession,
    user_id: int,
    user: dict | None,
    *,
    failed_thread_id: int,
    problem: bool = False,
    suggestion: bool = False,
) -> ClientThread | None:
    chat = chat_id()
    if not chat:
        return None
    await lock_user(session, user_id)
    row = await get_by_user_id(session, user_id)
    if row is not None and row.is_active and row.thread_id != failed_thread_id:
        if problem or suggestion:
            return await refresh_title(session, row, user or {}, problem=problem, suggestion=suggestion)
        await session.commit()
        return row

    profile = user or (user_from_row(row) if row is not None else {"id": user_id})
    next_problem, next_suggestion, mark = flags(row, problem=problem, suggestion=suggestion)
    thread_id = await create_forum_topic(
        chat,
        topic_title(profile, user_id),
        icon=topic_icon(mark),
    )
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
    copy_names(row, profile)
    row.reported_problem = next_problem
    row.sent_suggestion = next_suggestion
    row.topic_mark = mark
    return await save_row(session, row, profile)
