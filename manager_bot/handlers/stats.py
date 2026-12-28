from __future__ import annotations

import uuid
from asyncio import to_thread

from aiogram.exceptions import TelegramAPIError
from aiogram.filters import BaseFilter, Command
from aiogram.types import CallbackQuery, Message

from app.config import get_settings
from app.db import SessionLocal
from app.reporting.digest import send_today_digest
from app.reporting.manager_chat import (
    digest_outbound_thread_id,
    manager_admin_ids,
    manager_chat_id,
)
from app.reporting.period_reports import send_monthly_report, send_weekly_report
from app.reporting.queries import order_card, user_card
from app.reporting.telegram import send_manager_message_sync
from manager_bot.handlers.broadcast import delete_quiet
from manager_bot.keyboards import stats_cancel_keyboard, stats_menu_keyboard
from manager_bot.stats_session import (
    AWAIT_ORDER,
    AWAIT_USER,
    INPUT_STEPS,
    clear_session,
    load_session,
    save_session,
)
from manager_bot.texts import (
    STATS_BAD_ORDER_UUID,
    STATS_BAD_USER_ID,
    STATS_CANCELLED,
    STATS_MENU_HEADER,
    STATS_ORDER_NOT_FOUND,
    STATS_PROMPT_ORDER,
    STATS_PROMPT_USER,
    STATS_SENT_MONTH,
    STATS_SENT_MONTH_FAIL,
    STATS_SENT_TODAY,
    STATS_SENT_TODAY_FAIL,
    STATS_SENT_WEEK,
    STATS_SENT_WEEK_FAIL,
    STATS_USER_NOT_FOUND,
)


def _allowed(user_id: int | None, chat_id: int | None) -> bool:
    if user_id is None or chat_id is None:
        return False
    admins = manager_admin_ids()
    if not admins or user_id not in admins:
        return False
    mgr = manager_chat_id()
    return chat_id == mgr or chat_id == get_settings().feedback_chat_id


def _user_chat(message: Message) -> tuple[int | None, int | None]:
    user_id = message.from_user.id if message.from_user else None
    return user_id, message.chat.id


def _callback_user_chat(callback: CallbackQuery) -> tuple[int | None, int | None]:
    user_id = callback.from_user.id if callback.from_user else None
    message = callback.message
    if message is None:
        return user_id, None
    return user_id, message.chat.id


async def _send_menu(message: Message, *, text: str | None = None) -> None:
    body = text or STATS_MENU_HEADER
    await message.answer(body, reply_markup=stats_menu_keyboard())


async def _run_today() -> str:
    async with SessionLocal() as session:
        ok = await session.run_sync(lambda db: send_today_digest(db))
    return STATS_SENT_TODAY if ok else STATS_SENT_TODAY_FAIL


async def _run_week() -> str:
    async with SessionLocal() as session:
        ok = await session.run_sync(lambda db: send_weekly_report(db))
    return STATS_SENT_WEEK if ok else STATS_SENT_WEEK_FAIL


async def _run_month() -> str:
    async with SessionLocal() as session:
        ok = await session.run_sync(lambda db: send_monthly_report(db))
    return STATS_SENT_MONTH if ok else STATS_SENT_MONTH_FAIL


async def _run_order(oid: uuid.UUID) -> tuple[str, str | None]:
    thread = digest_outbound_thread_id()
    async with SessionLocal() as session:
        text = await session.run_sync(lambda db: order_card(db, oid))
    if not text:
        return STATS_ORDER_NOT_FOUND, None
    await to_thread(lambda: send_manager_message_sync(text=text, thread_id=thread))
    return text[:4000], text[:4000]


async def _run_user(uid: int) -> tuple[str, str | None]:
    thread = digest_outbound_thread_id()
    async with SessionLocal() as session:
        text = await session.run_sync(lambda db: user_card(db, uid))
    if not text:
        return STATS_USER_NOT_FOUND, None
    await to_thread(lambda: send_manager_message_sync(text=text, thread_id=thread))
    return text[:4000], text[:4000]


async def _dispatch_text_command(message: Message, parts: list[str]) -> bool:
    """Legacy: /stats today|week|month|order …|user …. Returns True if handled."""
    sub = parts[1].lower()
    if sub == "today":
        await message.answer(await _run_today(), reply_markup=stats_menu_keyboard())
        return True
    if sub == "week":
        await message.answer(await _run_week(), reply_markup=stats_menu_keyboard())
        return True
    if sub == "month":
        await message.answer(await _run_month(), reply_markup=stats_menu_keyboard())
        return True
    if sub == "order" and len(parts) >= 3:
        try:
            oid = uuid.UUID(parts[2])
        except ValueError:
            await message.answer(STATS_BAD_ORDER_UUID, reply_markup=stats_menu_keyboard())
            return True
        summary, detail = await _run_order(oid)
        await message.answer(detail or summary, reply_markup=stats_menu_keyboard())
        return True
    if sub == "user" and len(parts) >= 3:
        if not parts[2].isdigit():
            await message.answer(STATS_BAD_USER_ID, reply_markup=stats_menu_keyboard())
            return True
        summary, detail = await _run_user(int(parts[2]))
        await message.answer(detail or summary, reply_markup=stats_menu_keyboard())
        return True
    return False


async def on_stats(message: Message) -> None:
    user_id, chat_id = _user_chat(message)
    if not _allowed(user_id, chat_id) or user_id is None or chat_id is None:
        admins = manager_admin_ids()
        if not admins:
            await message.answer(
                "Команда /stats не настроена: в .env нужен MANAGER_ADMIN_IDS "
                "(ваш Telegram user id через запятую)."
            )
        elif user_id is not None:
            await message.answer(
                f"Нет доступа к /stats. Добавьте id {user_id} в MANAGER_ADMIN_IDS."
            )
        return

    parts = (message.text or "").split()
    if len(parts) >= 2 and await _dispatch_text_command(message, parts):
        clear_session(user_id)
        return

    clear_session(user_id)
    await delete_quiet(message.bot, chat_id, message.message_id)
    await _send_menu(message)


async def on_stats_callback(callback: CallbackQuery) -> None:
    user_id, chat_id = _callback_user_chat(callback)
    if not _allowed(user_id, chat_id) or user_id is None or chat_id is None:
        await callback.answer()
        return

    data = callback.data or ""
    if not data.startswith("stats:"):
        await callback.answer()
        return

    message = callback.message
    bot = callback.bot
    if message is None or bot is None:
        await callback.answer()
        return

    action = data.removeprefix("stats:")

    if action == "cancel":
        clear_session(user_id)
        await delete_quiet(bot, chat_id, message.message_id)
        await callback.answer(STATS_CANCELLED)
        await _send_menu(message)
        return

    if action == "menu":
        clear_session(user_id)
        await message.edit_text(STATS_MENU_HEADER, reply_markup=stats_menu_keyboard())
        await callback.answer()
        return

    if action in ("today", "week", "month"):
        await callback.answer()
        if action == "today":
            result = await _run_today()
        elif action == "week":
            result = await _run_week()
        else:
            result = await _run_month()
        await message.edit_text(result, reply_markup=stats_menu_keyboard())
        return

    if action == "order":
        save_session(user_id, {"step": AWAIT_ORDER, "prompt_message_id": message.message_id})
        await message.edit_text(STATS_PROMPT_ORDER, reply_markup=stats_cancel_keyboard())
        await callback.answer()
        return

    if action == "user":
        save_session(user_id, {"step": AWAIT_USER, "prompt_message_id": message.message_id})
        await message.edit_text(STATS_PROMPT_USER, reply_markup=stats_cancel_keyboard())
        await callback.answer()
        return

    await callback.answer()


async def on_stats_message(message: Message) -> None:
    user_id, chat_id = _user_chat(message)
    if not _allowed(user_id, chat_id) or user_id is None or chat_id is None:
        return

    session = await to_thread(load_session, user_id)
    if not session or session.get("step") not in INPUT_STEPS:
        return

    step = session["step"]
    raw = (message.text or "").strip()
    await delete_quiet(message.bot, chat_id, message.message_id)

    if step == AWAIT_ORDER:
        try:
            oid = uuid.UUID(raw)
        except ValueError:
            prompt_id = session.get("prompt_message_id")
            if prompt_id:
                try:
                    await message.bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=int(prompt_id),
                        text=f"{STATS_BAD_ORDER_UUID}\n\n{STATS_PROMPT_ORDER}",
                        reply_markup=stats_cancel_keyboard(),
                    )
                except TelegramAPIError:
                    await message.answer(STATS_BAD_ORDER_UUID, reply_markup=stats_cancel_keyboard())
            else:
                await message.answer(STATS_BAD_ORDER_UUID, reply_markup=stats_cancel_keyboard())
            save_session(user_id, session)
            return
        summary, detail = await _run_order(oid)
        clear_session(user_id)
        prompt_id = session.get("prompt_message_id")
        body = detail or summary
        if prompt_id:
            try:
                await message.bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=int(prompt_id),
                    text=body,
                    reply_markup=stats_menu_keyboard(),
                )
            except TelegramAPIError:
                await message.answer(body, reply_markup=stats_menu_keyboard())
        else:
            await message.answer(body, reply_markup=stats_menu_keyboard())
        return

    if step == AWAIT_USER:
        if not raw.isdigit():
            prompt_id = session.get("prompt_message_id")
            if prompt_id:
                try:
                    await message.bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=int(prompt_id),
                        text=f"{STATS_BAD_USER_ID}\n\n{STATS_PROMPT_USER}",
                        reply_markup=stats_cancel_keyboard(),
                    )
                except TelegramAPIError:
                    await message.answer(STATS_BAD_USER_ID, reply_markup=stats_cancel_keyboard())
            else:
                await message.answer(STATS_BAD_USER_ID, reply_markup=stats_cancel_keyboard())
            save_session(user_id, session)
            return
        summary, detail = await _run_user(int(raw))
        clear_session(user_id)
        prompt_id = session.get("prompt_message_id")
        body = detail or summary
        if prompt_id:
            try:
                await message.bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=int(prompt_id),
                    text=body,
                    reply_markup=stats_menu_keyboard(),
                )
            except TelegramAPIError:
                await message.answer(body, reply_markup=stats_menu_keyboard())
        else:
            await message.answer(body, reply_markup=stats_menu_keyboard())


class HasStatsSession(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        user_id, chat_id = _user_chat(message)
        if not _allowed(user_id, chat_id) or user_id is None:
            return False
        if message.text and message.text.startswith("/"):
            return False
        session = await to_thread(load_session, user_id)
        return bool(session and session.get("step") in INPUT_STEPS)