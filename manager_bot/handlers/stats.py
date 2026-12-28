import uuid
from asyncio import to_thread

from aiogram.filters import Command
from aiogram.types import Message

from app.config import get_settings
from app.db import SessionLocal
from app.reporting.digest import send_today_digest
from app.reporting.period_reports import send_monthly_report, send_weekly_report
from app.reporting.manager_chat import digest_thread_id, manager_admin_ids, manager_chat_id
from app.reporting.queries import order_card, user_card
from app.reporting.telegram import send_manager_message_sync

CMD = "stats"


def _allowed(user_id: int | None, chat_id: int | None) -> bool:
    if user_id is None or chat_id is None:
        return False
    admins = manager_admin_ids()
    if not admins or user_id not in admins:
        return False
    mgr = manager_chat_id()
    return chat_id == mgr or chat_id == get_settings().feedback_chat_id


async def on_stats(message: Message) -> None:
    user_id = message.from_user.id if message.from_user else None
    if not _allowed(user_id, message.chat.id):
        admins = manager_admin_ids()
        if not admins:
            await message.answer(
                "Команда /stats не настроена: в .env нужен MANAGER_ADMIN_IDS "
                "(ваш Telegram user id через запятую)."
            )
        elif user_id is not None:
            await message.answer(
                f"Нет доступа к /stats. Добавьте id {user_id} в MANAGER_ADMIN_IDS."
            )
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer(
            "Использование: /stats today | week | month | order <uuid> | user <telegram_id>"
        )
        return
    sub = parts[1].lower()
    thread = digest_thread_id()

    if sub == "today":
        async with SessionLocal() as session:
            ok = await session.run_sync(lambda db: send_today_digest(db))
        await message.answer("Сводка отправлена." if ok else "Не удалось отправить сводку.")
        return

    if sub == "week":
        async with SessionLocal() as session:
            ok = await session.run_sync(lambda db: send_weekly_report(db))
        await message.answer("Недельный отчёт отправлен." if ok else "Не удалось отправить отчёт.")
        return

    if sub == "month":
        async with SessionLocal() as session:
            ok = await session.run_sync(lambda db: send_monthly_report(db))
        await message.answer("Месячный отчёт отправлен." if ok else "Не удалось отправить отчёт.")
        return

    if sub == "order" and len(parts) >= 3:
        try:
            oid = uuid.UUID(parts[2])
        except ValueError:
            await message.answer("Неверный UUID заказа.")
            return
        async with SessionLocal() as session:
            text = await session.run_sync(lambda db: order_card(db, oid))
        if not text:
            await message.answer("Заказ не найден.")
            return
        await to_thread(lambda: send_manager_message_sync(text=text, thread_id=thread))
        await message.answer(text[:4000])
        return

    if sub == "user" and len(parts) >= 3:
        if not parts[2].isdigit():
            await message.answer("Укажите числовой telegram id.")
            return
        uid = int(parts[2])
        async with SessionLocal() as session:
            text = await session.run_sync(lambda db: user_card(db, uid))
        if not text:
            await message.answer("Пользователь не найден.")
            return
        await to_thread(lambda: send_manager_message_sync(text=text, thread_id=thread))
        await message.answer(text[:4000])
        return

    await message.answer(
        "Использование: /stats today | week | month | order <uuid> | user <telegram_id>"
    )