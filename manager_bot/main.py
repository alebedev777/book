import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import BotCommand

from app.config import get_settings
from app.telegram.bots import manager_bot_token
from manager_bot.handlers.broadcast import (
    DigestThreadFilter,
    HasBroadcastDraft,
    manager_chat_ids,
    on_ad,
    on_broadcast_callback,
    on_broadcast_message,
)
from manager_bot.handlers.stats import HasStatsSession, on_stats, on_stats_callback, on_stats_message
from manager_bot.handlers.support import relay_manager
from manager_bot.texts import CMD_AD_DESC, CMD_STATS_DESC

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main() -> None:
    token = manager_bot_token()
    if not token:
        raise RuntimeError("MANAGER_BOT_TOKEN is required")

    settings = get_settings()
    bot = Bot(token=token)
    dp = Dispatcher()

    manager_chats = manager_chat_ids()
    if not manager_chats:
        raise RuntimeError("MANAGER_CHAT_ID or FEEDBACK_CHAT_ID is required for manager bot")

    digest = DigestThreadFilter()
    dp.message.register(on_ad, Command("ad"), F.chat.id.in_(manager_chats), digest)
    dp.message.register(on_broadcast_message, F.chat.id.in_(manager_chats), digest, HasBroadcastDraft())
    dp.callback_query.register(
        on_broadcast_callback,
        F.data.startswith("broadcast:"),
        F.message.chat.id.in_(manager_chats),
    )
    dp.message.register(on_stats, Command("stats"), F.chat.id.in_(manager_chats), digest)
    dp.message.register(
        on_stats_message,
        F.chat.id.in_(manager_chats),
        digest,
        HasStatsSession(),
    )
    dp.callback_query.register(
        on_stats_callback,
        F.data.startswith("stats:"),
        F.message.chat.id.in_(manager_chats),
    )

    if settings.feedback_chat_id:
        dp.message.register(relay_manager, F.chat.id == settings.feedback_chat_id)
        dp.edited_message.register(relay_manager, F.chat.id == settings.feedback_chat_id)
    if settings.manager_chat_id and settings.manager_chat_id != settings.feedback_chat_id:
        dp.message.register(relay_manager, F.chat.id == settings.manager_chat_id)
        dp.edited_message.register(relay_manager, F.chat.id == settings.manager_chat_id)

    await bot.set_my_commands([
        BotCommand(command="stats", description=CMD_STATS_DESC),
        BotCommand(command="ad", description=CMD_AD_DESC),
    ])
    logger.info("Manager bot polling started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())