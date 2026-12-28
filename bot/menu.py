import logging

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select

from app.characters.service import upsert_user
from app.db import SessionLocal
from app.models import Character, User
from app.orders.present import book_title, list_done_books
from app.commerce.store import account
from bot.keyboards import create_button, create_markup
from bot.payload import tg_user
from bot.texts import BOOKS_EMPTY, BTN_BOOKS_NEXT, BTN_BOOKS_PREV, PARSE_MODE, balance_card, books_list_text

logger = logging.getLogger(__name__)


async def show_menu(message: Message, user: User, text: str, markup=None, *, parse_mode: str | None = PARSE_MODE) -> None:
    """Keep the menu visible at the bottom of the chat."""
    extra = {"parse_mode": parse_mode} if parse_mode else {}
    async with SessionLocal() as session:
        saved = await session.get(User, user.telegram_user_id)
        if saved is None:
            return
        previous_id = saved.bot_menu_message_id
        # Editing an older card does not bring it back into view in Telegram.
        from_user = message.from_user is not None and not message.from_user.is_bot
        if previous_id and not from_user:
            try:
                await message.bot.edit_message_text(
                    chat_id=message.chat.id, message_id=previous_id,
                    text=text, reply_markup=markup, **extra,
                )
                return
            except TelegramBadRequest as exc:
                if "message is not modified" in str(exc).lower():
                    return
                logger.info("Menu edit failed; replacing card: %s", exc)
        sent = await message.answer(text, reply_markup=markup, **extra)
        saved.bot_menu_message_id = sent.message_id
        await session.commit()
        if previous_id and previous_id != sent.message_id:
            try:
                await message.bot.delete_message(chat_id=message.chat.id, message_id=previous_id)
            except TelegramAPIError:
                logger.info("Could not remove previous menu card")


async def remember_user(telegram_user, code: str | None = None) -> User:
    async with SessionLocal() as session:
        return await upsert_user(session, tg_user(telegram_user), referral_code=code)


async def show_balance(message: Message, user: User) -> None:
    async with SessionLocal() as session:
        store = await session.run_sync(account, user)
        names = {}
        if store["singles"] or store["subscriptions"]:
            result = await session.execute(select(Character.id, Character.name).where(
                Character.telegram_user_id == user.telegram_user_id
            ))
            names = {str(key): name for key, name in result}
    await show_menu(message, user, *balance_card(user, store, names))


async def show_books(message: Message, user: User, page: int) -> None:
    async with SessionLocal() as session:
        books = await list_done_books(session, user.telegram_user_id)
    if not books:
        await show_menu(message, user, BOOKS_EMPTY, create_markup(user))
        return
    size = 5
    page = max(0, min(page, (len(books) - 1) // size))
    rows = [[InlineKeyboardButton(text=book_title(book)[:60], callback_data=f"book:{book.id}")]
            for book in books[page * size:(page + 1) * size]]
    nav = []
    if page:
        nav.append(InlineKeyboardButton(text=BTN_BOOKS_PREV, callback_data=f"books:{page - 1}"))
    if (page + 1) * size < len(books):
        nav.append(InlineKeyboardButton(text=BTN_BOOKS_NEXT, callback_data=f"books:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([create_button(user)])
    pages = (len(books) + size - 1) // size
    await show_menu(message, user, books_list_text(page + 1, pages),
                    InlineKeyboardMarkup(inline_keyboard=rows))
