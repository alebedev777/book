from aiogram.types import Message

from app.support.threads import relay_manager_message
from app.db import SessionLocal
from bot.payload import api_message


async def relay_manager(message: Message) -> None:
    async with SessionLocal() as session:
        await relay_manager_message(session, api_message(message), message.chat.id)