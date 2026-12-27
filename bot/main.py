import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import BotCommand

from app.client_threads import sync_topic_icons
from app.config import get_settings
from app.db import SessionLocal, ensure_schema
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
from bot.keyboards import (
    BALANCE,
    BOOKS,
    CREATE,
    IDEAS,
    INVITE,
    MENU,
    OLD_BALANCE,
    ideas_intervals,
    invite_markup,
    navigation_keyboard,
)
from bot.menu import remember_user, show_menu
from bot.texts import balance_card, book_word, ideas_card, invite_text

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main() -> None:
    settings = get_settings()
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN is required")

    ensure_schema()
    async with SessionLocal() as session:
        await sync_topic_icons(session)
    bot = Bot(token=settings.bot_token)
    me = await bot.get_me()
    runtime.BOT_USERNAME = (settings.bot_username or me.username or "").lstrip("@")
    dp = Dispatcher()
    dp.message.register(on_start, CommandStart())
    dp.message.register(on_balance, F.chat.type == "private", Command("balance"))
    dp.message.register(on_link, Command("link"))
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
            BotCommand(command="start", description="Начало"),
            BotCommand(command="balance", description="Бесплатная книга, подписка и озвучки"),
            BotCommand(command="link", description="Реферальная ссылка"),
        ]
    )
    logger.info("Bot polling started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
