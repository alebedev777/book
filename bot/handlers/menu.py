import logging

from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message

from bot.keyboards import create_markup, invite_markup, navigation_keyboard
from bot.menu import remember_user, show_balance, show_books, show_menu
from bot.payload import start_code
from bot.texts import (
    BALANCE,
    BOOKS,
    CREATE,
    IDEAS,
    INVITE,
    OLD_BALANCE,
    PARSE_MODE,
    create_title,
    ideas_card,
    invite_text,
    start_greeting,
    start_invitation,
)

logger = logging.getLogger(__name__)


async def on_start(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user, start_code(message))
    await message.answer(
        start_greeting(gift_available=user.gift_available),
        reply_markup=navigation_keyboard(),
        parse_mode=PARSE_MODE,
    )
    await message.answer(
        start_invitation(gift_available=user.gift_available),
        reply_markup=create_markup(user),
        parse_mode=PARSE_MODE,
    )


async def on_balance(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user)
    await show_balance(message, user)


async def on_link(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user)
    await show_menu(message, user, invite_text(user), invite_markup(user), parse_mode=PARSE_MODE)


async def on_navigation(message: Message) -> None:
    if message.from_user is None:
        return
    try:
        await message.delete()
    except TelegramAPIError:
        logger.warning("Could not remove navigation message")
    if message.text in (BALANCE, OLD_BALANCE):
        await on_balance(message)
    elif message.text == INVITE:
        await on_link(message)
    else:
        user = await remember_user(message.from_user)
        if message.text == CREATE:
            await show_menu(message, user, create_title(gift_available=user.gift_available), create_markup(user))
        elif message.text == BOOKS:
            await show_books(message, user, 0)
        elif message.text == IDEAS:
            await show_menu(message, user, *ideas_card(user.ideas_enabled, user.ideas_date, user.ideas_interval_days))
        else:
            await show_balance(message, user)


async def on_balance_click(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    user = await remember_user(callback.from_user)
    await show_balance(callback.message, user)
    await callback.answer()


async def on_link_click(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    user = await remember_user(callback.from_user)
    await show_menu(callback.message, user, invite_text(user), invite_markup(user), parse_mode=PARSE_MODE)
    await callback.answer()