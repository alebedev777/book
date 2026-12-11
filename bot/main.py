import asyncio
import logging
import sys
import uuid
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.billing import (  # noqa: E402
    BillingError,
    billing_message,
    confirm_stub_payment,
    create_pending_payment,
    format_rub,
    referral_link,
)
from app.bot_notify import send_text  # noqa: E402
from app.characters_service import upsert_user  # noqa: E402
from app.client_threads import relay_client_message, relay_manager_message, sync_topic_icons  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import SessionLocal, ensure_schema  # noqa: E402
from app.models import User  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_USERNAME = ""


def main_keyboard(url: str) -> InlineKeyboardMarkup:
    settings = get_settings()
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="Создать книгу", web_app=WebAppInfo(url=url))],
    ]
    if settings.payments_enabled:
        rows.append([InlineKeyboardButton(text="Баланс", callback_data="balance")])
        rows.append(
            [
                InlineKeyboardButton(text="1 книга", callback_data="buy:1"),
                InlineKeyboardButton(text="5 книг", callback_data="buy:5"),
                InlineKeyboardButton(text="10 книг", callback_data="buy:10"),
            ]
        )
        rows.append([InlineKeyboardButton(text="Моя ссылка", callback_data="link")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def tg_user(user) -> dict:
    return {
        "id": user.id,
        "first_name": user.first_name or "",
        "last_name": user.last_name,
        "username": user.username,
        "language_code": getattr(user, "language_code", None),
    }


def api_message(message: Message) -> dict:
    data: dict = {
        "text": message.text,
        "caption": message.caption,
        "message_thread_id": message.message_thread_id,
    }
    user = message.from_user
    if user is not None:
        data["from"] = {
            "id": user.id,
            "is_bot": user.is_bot,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }
    if message.document is not None:
        data["document"] = {"file_id": message.document.file_id}
    if message.photo:
        data["photo"] = [{"file_id": item.file_id} for item in message.photo]
    if message.video is not None:
        data["video"] = {"file_id": message.video.file_id}
    if message.audio is not None:
        data["audio"] = {"file_id": message.audio.file_id}
    if message.voice is not None:
        data["voice"] = {"file_id": message.voice.file_id}
    origin = message.forward_origin
    if origin is not None:
        origin_type = getattr(origin, "type", None)
        kind = getattr(origin_type, "value", origin_type)
        sender = getattr(origin, "sender_user", None)
        if kind == "user":
            data["forward_origin"] = {
                "type": "user",
                "sender_user": {"is_bot": bool(sender and sender.is_bot)},
            }
    forward_from = getattr(message, "forward_from", None)
    if forward_from is not None:
        data["forward_from"] = {"is_bot": forward_from.is_bot}
    return data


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


def start_code(message: Message) -> str | None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        return None
    payload = parts[1].strip()
    if not payload.startswith("ref_"):
        return None
    code = payload[4:].strip()
    if not code or len(code) > 16:
        return None
    return code


def balance_text(user: User) -> str:
    return (
        f"Книг сейчас: {user.books_balance}\n"
        f"Куплено книг: {user.books_purchased}\n"
        f"Оплачено: {format_rub(user.amount_paid_minor)}"
    )


def link_for(user: User) -> str:
    link = referral_link(user.referral_code, BOT_USERNAME)
    if link:
        return link
    return f"Код приглашения: {user.referral_code}"


async def remember_user(telegram_user, code: str | None = None) -> User:
    async with SessionLocal() as session:
        return await upsert_user(session, tg_user(telegram_user), referral_code=code)


async def on_start(message: Message) -> None:
    if message.from_user is None:
        return
    settings = get_settings()
    user = await remember_user(message.from_user, start_code(message))
    await message.answer(
        "Привет! Я помогу создать персональную детскую книгу с важным жизненным уроком.\n\n"
        "Откройте мини-приложение, выберите тему, стиль, имя ребёнка и фото — книга придёт сюда в PDF.\n\n"
        + balance_text(user),
        reply_markup=main_keyboard(settings.mini_app_url),
    )


async def on_balance(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user)
    await message.answer(balance_text(user), reply_markup=main_keyboard(get_settings().mini_app_url))


async def on_link(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user)
    await message.answer(
        "Этой ссылкой можно пригласить человека. Когда он впервые оплатит пакет, вам начислится "
        f"{get_settings().referral_bonus_books} кн.\n\n{link_for(user)}"
    )


async def on_balance_click(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    user = await remember_user(callback.from_user)
    await callback.message.answer(balance_text(user), reply_markup=main_keyboard(get_settings().mini_app_url))
    await callback.answer()


async def on_link_click(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    user = await remember_user(callback.from_user)
    await callback.message.answer(
        "Этой ссылкой можно пригласить человека. Когда он впервые оплатит пакет, вам начислится "
        f"{get_settings().referral_bonus_books} кн.\n\n{link_for(user)}"
    )
    await callback.answer()


async def on_buy(callback: CallbackQuery) -> None:
    if not get_settings().payments_enabled:
        if callback.message is not None:
            await callback.message.answer(billing_message("payments_disabled"))
        await callback.answer()
        return
    if callback.from_user is None or callback.message is None or not callback.data:
        await callback.answer()
        return
    try:
        pack_size = int(callback.data.split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer("Такого пакета нет")
        return
    user = await remember_user(callback.from_user)
    try:
        async with SessionLocal() as session:
            fresh = await session.get(User, user.telegram_user_id)
            if fresh is None:
                raise BillingError("payment_not_found")
            payment = await create_pending_payment(session, fresh, pack_size)
    except BillingError as exc:
        await callback.message.answer(billing_message(str(exc)))
        await callback.answer()
        return

    text = f"Пакет: {payment.pack_size} кн. К оплате {format_rub(payment.amount_minor)}."
    markup = None
    settings = get_settings()
    if settings.payments_stub:
        text += "\n\nОплата провайдером ещё не подключена. Для проверки можно отметить платёж оплаченным."
        markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Отметить оплаченным", callback_data=f"pay:{payment.id}")]
            ]
        )
    else:
        text += "\n\nПлатёж сохранён и ждёт подключения оплаты."
    await callback.message.answer(text, reply_markup=markup)
    await callback.answer()


async def on_pay(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None or not callback.data:
        await callback.answer()
        return
    try:
        payment_id = uuid.UUID(callback.data.split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer("Платёж не найден")
        return
    settings = get_settings()
    try:
        async with SessionLocal() as session:
            _payment, user, referrer_id = await confirm_stub_payment(
                session, payment_id, callback.from_user.id
            )
    except BillingError as exc:
        await callback.message.answer(billing_message(str(exc)))
        await callback.answer()
        return
    await callback.message.answer(
        "Оплата отмечена.\n" + balance_text(user),
        reply_markup=main_keyboard(settings.mini_app_url),
    )
    await callback.answer("Оплата отмечена")
    if referrer_id is not None:
        try:
            await send_text(
                telegram_user_id=referrer_id,
                text=(
                    "По вашей ссылке оплатили пакет. "
                    f"На баланс начислено {settings.referral_bonus_books} кн."
                ),
            )
        except Exception:
            logger.exception("referrer notice failed user=%s", referrer_id)


async def main() -> None:
    global BOT_USERNAME
    settings = get_settings()
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN is required")

    ensure_schema()
    async with SessionLocal() as session:
        await sync_topic_icons(session)
    bot = Bot(token=settings.bot_token)
    me = await bot.get_me()
    BOT_USERNAME = (settings.bot_username or me.username or "").lstrip("@")
    dp = Dispatcher()
    dp.message.register(on_start, CommandStart())
    dp.message.register(on_balance, Command("balance"))
    dp.message.register(on_link, Command("link"))
    dp.callback_query.register(on_balance_click, F.data == "balance")
    dp.callback_query.register(on_link_click, F.data == "link")
    dp.callback_query.register(on_buy, F.data.startswith("buy:"))
    dp.callback_query.register(on_pay, F.data.startswith("pay:"))

    @dp.message(F.web_app_data)
    async def on_web_app_data(message: Message) -> None:
        await message.answer("Спасибо! Когда книга будет готова, я пришлю PDF в этот чат.")

    dp.message.register(relay_private, F.chat.type == "private")
    dp.edited_message.register(relay_private, F.chat.type == "private")
    if settings.feedback_chat_id:
        dp.message.register(relay_manager, F.chat.id == settings.feedback_chat_id)
        dp.edited_message.register(relay_manager, F.chat.id == settings.feedback_chat_id)

    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Начало"),
            BotCommand(command="balance", description="Баланс книг"),
            BotCommand(command="link", description="Реферальная ссылка"),
        ]
    )
    logger.info("Bot polling started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
