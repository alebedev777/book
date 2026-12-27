import logging
import uuid

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from app.config import get_settings
from app.db import SessionLocal
from app.models import OrderStatus
from app.order_present import get_order_for_user, resend_book
from bot.menu import remember_user, show_books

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
            await callback.answer("Книга не найдена", show_alert=True)
            return
        try:
            await resend_book(order)
        except Exception:
            logger.exception("Book resend failed")
            await callback.answer("Не удалось отправить книгу. Попробуйте ещё раз.", show_alert=True)
            return
    await callback.answer("Книга отправлена в чат")


async def on_book_video(callback: CallbackQuery) -> None:
    settings = get_settings()
    if not settings.book_video_enabled or not settings.narration_key:
        await callback.answer("Озвучка сейчас недоступна", show_alert=True)
        return
    try:
        order_id = uuid.UUID((callback.data or "").removeprefix("video:"))
    except ValueError:
        await callback.answer("Книга не найдена", show_alert=True)
        return
    user_id = callback.from_user.id
    async with SessionLocal() as session:
        order = await get_order_for_user(session, order_id, user_id)
        if not order or order.status != OrderStatus.done or not (order.story_json or {}).get("pages"):
            await callback.answer("Книга недоступна", show_alert=True)
            return
    await callback.answer("Подтвердите выбор книги в приложении")
    if callback.message:
        url = settings.mini_app_url
        url += ("&" if "?" in url else "?") + f"video={order_id}"
        await callback.message.answer("Видео оплачивается отдельно. Для готового видео повторная отправка бесплатна.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                text="Открыть книгу", web_app=WebAppInfo(url=url))]]))
