import logging
import uuid

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from app.config import get_settings
from app.db import SessionLocal
from app.models import OrderStatus
from app.orders.present import get_order_for_user, resend_book
from bot.menu import remember_user, show_books
from bot.texts import (
    BOOK_NOT_FOUND,
    BOOK_SEND_FAILED,
    BOOK_SENT,
    BOOK_UNAVAILABLE,
    BTN_OPEN_BOOK,
    PARSE_MODE,
    VIDEO_CONFIRM_IN_APP,
    VIDEO_PAY_NOTE,
    VIDEO_UNAVAILABLE,
)

logger = logging.getLogger(__name__)


async def on_book_navigation(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None or not callback.data:
        await callback.answer()
        return
    user = await remember_user(callback.from_user)
    kind, value = callback.data.split(":", 1)
    if kind == "books":
        await show_books(callback.message, user, int(value))
        await callback.answer()
        return
    async with SessionLocal() as session:
        order = await get_order_for_user(session, uuid.UUID(value), user.telegram_user_id)
        if order is None:
            await callback.answer(BOOK_NOT_FOUND, show_alert=True)
            return
        try:
            await resend_book(order)
        except Exception:
            logger.exception("Book resend failed")
            await callback.answer(BOOK_SEND_FAILED, show_alert=True)
            return
    await callback.answer(BOOK_SENT)


async def on_book_video(callback: CallbackQuery) -> None:
    settings = get_settings()
    if not settings.book_video_enabled or not settings.narration_key:
        await callback.answer(VIDEO_UNAVAILABLE, show_alert=True)
        return
    try:
        order_id = uuid.UUID((callback.data or "").removeprefix("video:"))
    except ValueError:
        await callback.answer(BOOK_NOT_FOUND, show_alert=True)
        return
    user_id = callback.from_user.id
    async with SessionLocal() as session:
        order = await get_order_for_user(session, order_id, user_id)
        if not order or order.status != OrderStatus.done or not (order.story_json or {}).get("pages"):
            await callback.answer(BOOK_UNAVAILABLE, show_alert=True)
            return
    await callback.answer(VIDEO_CONFIRM_IN_APP)
    if callback.message:
        url = settings.mini_app_url
        url += ("&" if "?" in url else "?") + f"video={order_id}"
        await callback.message.answer(
            VIDEO_PAY_NOTE,
            parse_mode=PARSE_MODE,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                text=BTN_OPEN_BOOK, web_app=WebAppInfo(url=url))]]),
        )