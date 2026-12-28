import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import BotCommand

from app.support.threads import sync_topic_icons
from app.config import get_settings
from app.db import SessionLocal
from bot import runtime
from bot.handlers.books import on_book_navigation, on_book_video
from bot.handlers.ideas import on_ideas
from bot.handlers.menu import (
    on_balance,
    on_balance_click,
    on_link,
    on_link_click,
    on_navigation,
    on_start,
)
from bot.handlers.broadcast import (
    DigestThreadFilter,
    HasBroadcastDraft,
    manager_chat_ids,
    on_ad,
    on_broadcast_callback,
    on_broadcast_message,
)
from bot.handlers.stats import on_stats
from bot.handlers.support import on_web_app_data, relay_manager, relay_private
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
    dp.message.register(
        on_navigation,
        F.chat.type == "private",
        F.text.in_({CREATE, BOOKS, BALANCE, OLD_BALANCE, INVITE, IDEAS, MENU}),
    )
    dp.callback_query.register(on_ideas, F.data.startswith("ideas:"))
    dp.callback_query.register(on_book_navigation, F.data.startswith("books:"))
    dp.callback_query.register(on_book_navigation, F.data.startswith("book:"))
    dp.callback_query.register(on_book_video, F.data.startswith("video:"))
    dp.callback_query.register(on_balance_click, F.data == "balance")
    dp.callback_query.register(on_link_click, F.data == "link")
    dp.message.register(on_web_app_data, F.web_app_data)
    dp.message.register(relay_private, F.chat.type == "private")
    dp.edited_message.register(relay_private, F.chat.type == "private")
    manager_chats = manager_chat_ids()
    if manager_chats:
        digest = DigestThreadFilter()
        dp.message.register(on_ad, Command("ad"), F.chat.id.in_(manager_chats), digest)
        dp.message.register(on_broadcast_message, F.chat.id.in_(manager_chats), digest, HasBroadcastDraft())
        dp.callback_query.register(
            on_broadcast_callback,
            F.data.startswith("broadcast:"),
            F.message.chat.id.in_(manager_chats),
        )
        dp.message.register(on_stats, Command("stats"), F.chat.id.in_(manager_chats))
    dp.message.register(on_stats, F.chat.type == "private", Command("stats"))
    if settings.feedback_chat_id:
        dp.message.register(relay_manager, F.chat.id == settings.feedback_chat_id)
        dp.edited_message.register(relay_manager, F.chat.id == settings.feedback_chat_id)
    if settings.manager_chat_id and settings.manager_chat_id != settings.feedback_chat_id:
        dp.message.register(relay_manager, F.chat.id == settings.manager_chat_id)
        dp.edited_message.register(relay_manager, F.chat.id == settings.manager_chat_id)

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