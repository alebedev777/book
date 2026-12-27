from aiogram.types import Message

from app.client_threads import relay_client_message, relay_manager_message
from app.config import get_settings
from app.db import SessionLocal
from bot.payload import api_message
from bot.texts import PARSE_MODE, WEBAPP_THANKS


async def relay_private(message: Message) -> None:
    if message.from_user is None or not get_settings().feedback_chat_id:
        return
    text = (message.text or "").strip()
    caption = (message.caption or "").strip()
    if text.startswith("/") or caption.startswith("/"):
        return
    async with SessionLocal() as session:
        await relay_client_message(session, api_message(message))


async def relay_manager(message: Message) -> None:
    async with SessionLocal() as session:
        await relay_manager_message(session, api_message(message), message.chat.id)


async def on_web_app_data(message: Message) -> None:
    await message.answer(WEBAPP_THANKS, parse_mode=PARSE_MODE)
