from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram.types import CallbackQuery

from app.config import get_settings
from app.db import SessionLocal
from app.idea_schedule import SELECTABLE_INTERVALS
from app.models import User
from bot.keyboards import ideas_intervals
from bot.menu import remember_user, show_menu
from bot.texts import (
    IDEAS_DISABLED_TOAST,
    IDEAS_ENABLED_TOAST,
    IDEAS_FREQ_PROMPT,
    IDEAS_INTERVAL_UNAVAILABLE,
    IDEAS_NEED_MENU,
    ideas_card,
)


async def on_ideas(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    data = callback.data or ""
    if data == "ideas:intervals":
        user = await remember_user(callback.from_user)
        await show_menu(callback.message, user, IDEAS_FREQ_PROMPT, ideas_intervals())
        await callback.answer()
        return
    if data == "ideas:card":
        user = await remember_user(callback.from_user)
        await show_menu(callback.message, user, *ideas_card(user.ideas_enabled, user.ideas_date, user.ideas_interval_days))
        await callback.answer()
        return
    interval = None
    if data.startswith("ideas:interval:"):
        try:
            interval = int(data.removeprefix("ideas:interval:"))
        except ValueError:
            pass
        if interval not in SELECTABLE_INTERVALS:
            await callback.answer(IDEAS_INTERVAL_UNAVAILABLE, show_alert=True)
            return
    elif data != "ideas:off":
        await callback.answer()
        return
    selected = datetime.now(ZoneInfo(get_settings().suggestion_timezone)).date() + timedelta(days=interval) if interval else None
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
        if user is None:
            await callback.answer(IDEAS_NEED_MENU, show_alert=True)
            return
        user.ideas_enabled = selected is not None
        user.ideas_date = selected
        user.ideas_interval_days = interval
        enabled = user.ideas_enabled
        await session.commit()
    user = await remember_user(callback.from_user)
    await show_menu(callback.message, user, *ideas_card(enabled, selected, interval))
    await callback.answer(IDEAS_ENABLED_TOAST if enabled else IDEAS_DISABLED_TOAST)
