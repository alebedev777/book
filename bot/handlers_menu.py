import logging

from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message

from bot.keyboards import (
    BALANCE,
    BOOKS,
    CREATE,
    IDEAS,
    INVITE,
    OLD_BALANCE,
    create_markup,
    invite_markup,
    navigation_keyboard,
)
from bot.menu import remember_user, show_balance, show_books, show_menu
from bot.payload import start_code
from bot.texts import ideas_card, invite_text

logger = logging.getLogger(__name__)


async def on_start(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user, start_code(message))
    greeting = (
        "✨ «Смотри, это же я!»\n\n"
        "Представьте, как ребёнок открывает книгу и узнаёт себя на первой странице. "
        "А дальше его ждёт приключение, которое вы придумаете вместе."
        if user.gift_available else
        "📖 Рады снова вас видеть! О чём сегодня почитаем вместе?"
    )
    await message.answer(
        greeting,
        reply_markup=navigation_keyboard(),
    )
    invitation = (
        "🎁 Мини-книга из 4 страниц — в подарок. Добавьте имя, возраст и фото ребёнка, "
        "выберите тему и стиль иллюстраций. Пришлём сюда готовую книгу в PDF."
        if user.gift_available else
        "Можно придумать приключение перед сном или рассказать о том, что сейчас волнует ребёнка."
    )
    await message.answer(invitation, reply_markup=create_markup(user))


async def on_balance(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user)
    await show_balance(message, user)


async def on_link(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user)
    await show_menu(message, user, invite_text(user), invite_markup(user), parse_mode="Markdown")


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
            title = "Создать подарочную мини-книгу" if user.gift_available else "Создать полную книгу"
            await show_menu(message, user, title, create_markup(user))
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
    await show_menu(callback.message, user, invite_text(user), invite_markup(user), parse_mode="Markdown")
    await callback.answer()
