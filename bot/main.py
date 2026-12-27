import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import BotCommand

from app.client_threads import sync_topic_icons
from app.config import get_settings
from app.db import SessionLocal
from bot import runtime
from bot.handlers_books import on_book_navigation, on_book_video
from bot.handlers_ideas import on_ideas
from bot.handlers_menu import (
    on_balance,
    on_balance_click,
    on_link,
    on_link_click,
    on_navigation,
    on_start,
)
from bot.handlers_support import on_web_app_data, relay_manager, relay_private
from bot.keyboards import ideas_intervals, invite_markup, navigation_keyboard
from bot.menu import remember_user, show_menu
from bot.texts import (
    BALANCE,
    BOOKS,
    CMD_BALANCE,
    CMD_BALANCE_DESC,
    CMD_LINK,
    CMD_LINK_DESC,
    CMD_START,
    CMD_START_DESC,
    CREATE,
    IDEAS,
    INVITE,
    MENU,
    OLD_BALANCE,
    balance_card,
    book_word,
    ideas_card,
    invite_text,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main() -> None:
    settings = get_settings()
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN is required")

    async with SessionLocal() as session:
        await sync_topic_icons(session)
    bot = Bot(token=settings.bot_token)
    me = await bot.get_me()
    runtime.BOT_USERNAME = (settings.bot_username or me.username or "").lstrip("@")
    dp = Dispatcher()
    dp.message.register(on_start, CommandStart())
    dp.message.register(on_balance, F.chat.type == "private", Command(CMD_BALANCE))
    dp.message.register(on_link, Command(CMD_LINK))
    dp.message.register(on_navigation, F.chat.type == "private", F.text.in_({CREATE, BOOKS, BALANCE, OLD_BALANCE, INVITE, IDEAS, MENU}))
    dp.callback_query.register(on_ideas, F.data.startswith("ideas:"))
    dp.callback_query.register(on_book_navigation, F.data.startswith("books:"))
    dp.callback_query.register(on_book_navigation, F.data.startswith("book:"))
    dp.callback_query.register(on_book_video, F.data.startswith("video:"))
    dp.callback_query.register(on_balance_click, F.data == "balance")
    dp.callback_query.register(on_link_click, F.data == "link")
    dp.message.register(on_web_app_data, F.web_app_data)
    dp.message.register(relay_private, F.chat.type == "private")
    dp.edited_message.register(relay_private, F.chat.type == "private")
    if settings.feedback_chat_id:
        dp.message.register(relay_manager, F.chat.id == settings.feedback_chat_id)
        dp.edited_message.register(relay_manager, F.chat.id == settings.feedback_chat_id)

    await bot.set_my_commands(
        [
            BotCommand(command=CMD_START, description=CMD_START_DESC),
            BotCommand(command=CMD_BALANCE, description=CMD_BALANCE_DESC),
            BotCommand(command=CMD_LINK, description=CMD_LINK_DESC),
        ]
    )
    logger.info("Bot polling started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
