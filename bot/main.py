import asyncio
import logging
import sys
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    CopyTextButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    KeyboardButton,
    ReplyKeyboardMarkup,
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
from app.bot_notify import api_call, delete_message, send_text  # noqa: E402
from app.characters_service import upsert_user  # noqa: E402
from app.client_threads import relay_client_message, relay_manager_message, sync_topic_icons  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import SessionLocal, ensure_schema  # noqa: E402
from app.idea_schedule import INTERVAL_LABELS, SELECTABLE_INTERVALS  # noqa: E402
from app.models import OrderStatus, User  # noqa: E402
from app.order_present import book_title, list_done_books, get_order_for_user, resend_book  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_USERNAME = ""

CREATE = "📖 Создать книгу"
BOOKS = "📚 Мои книги"
BALANCE = "💳 Баланс"
INVITE = "🎁 Пригласить"
IDEAS = "💡 Идеи"
MENU = "🏠 Меню"


def navigation_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BOOKS), KeyboardButton(text=BALANCE)],
            [KeyboardButton(text=INVITE), KeyboardButton(text=IDEAS)],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


async def show_menu(message: Message, user: User, text: str, markup=None, *, parse_mode: str | None = None) -> None:
    """Keep the menu visible at the bottom of the chat."""
    extra = {"parse_mode": parse_mode} if parse_mode else {}
    async with SessionLocal() as session:
        saved = await session.get(User, user.telegram_user_id)
        if saved is None:
            return
        previous_id = saved.bot_menu_message_id
        # Editing an older card does not bring it back into view in Telegram.
        from_user = message.from_user is not None and not message.from_user.is_bot
        if previous_id and not from_user:
            try:
                await message.bot.edit_message_text(
                    chat_id=message.chat.id, message_id=previous_id,
                    text=text, reply_markup=markup, **extra,
                )
                return
            except TelegramBadRequest as exc:
                if "message is not modified" in str(exc).lower():
                    return
                logger.info("Menu edit failed; replacing card: %s", exc)
        sent = await message.answer(text, reply_markup=markup, **extra)
        saved.bot_menu_message_id = sent.message_id
        await session.commit()
        if previous_id and previous_id != sent.message_id:
            try:
                await message.bot.delete_message(chat_id=message.chat.id, message_id=previous_id)
            except TelegramAPIError:
                logger.info("Could not remove previous menu card")


def home_text(user: User) -> str:
    gift = "\nВам доступна подарочная мини-книга." if user.gift_available else ""
    if not get_settings().payments_enabled:
        return "Ваши книги\nВыберите раздел на клавиатуре." + gift
    return f"Ваши книги\nДоступно для создания: {user.books_balance}" + gift


def invite_text(user: User) -> str:
    bonus = get_settings().referral_bonus_books
    books = f"{bonus} {book_word(bonus)}"
    link = link_for(user)
    link_line = f"`{link}`" if link.startswith("https://") else link
    return (
        "*Пригласите друга*\n\n"
        "Отправьте ссылку другу, который ещё не открывал бота. "
        f"После его первой оплаты на ваш баланс придёт *{books}*.\n\n"
        "Нажмите на ссылку, чтобы скопировать:\n\n"
        f"{link_line}"
    )


def invite_markup(user: User) -> InlineKeyboardMarkup | None:
    link = referral_link(user.referral_code, BOT_USERNAME)
    if not link:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Скопировать ссылку", copy_text=CopyTextButton(text=link)),
    ]])


def book_word(count: int) -> str:
    if 11 <= count % 100 <= 14:
        return "книг"
    return {1: "книгу", 2: "книги", 3: "книги", 4: "книги"}.get(count % 10, "книг")


def ideas_card(enabled: bool, scheduled: date | None = None, interval: int | None = None) -> tuple[str, InlineKeyboardMarkup]:
    if enabled:
        text = "💡 Идеи для книг включены"
        if interval in INTERVAL_LABELS:
            text += f"\n{INTERVAL_LABELS[interval]}"
        if scheduled:
            text += f"\nСледующая идея — {scheduled:%d.%m.%Y}."
        text += "\n\nЧастоту можно изменить в любой момент."
    else:
        text = (
            "💡 О чём почитать вместе?\n\n"
            "Лисёнок взял на прогулку два мелка, "
            "но стеснялся позвать кого-нибудь рисовать.\n\n"
            "Спросите ребёнка: «Как лисёнку начать разговор?»\n\n"
            "Будем бесплатно присылать сюда темы для книг и подсказывать, о чём поговорить с ребёнком. "
            "Отключить можно в любой момент."
        )
    label = "Изменить частоту" if enabled else "Получать идеи"
    rows = [[InlineKeyboardButton(text=label, callback_data="ideas:intervals")]]
    if enabled:
        rows.append([InlineKeyboardButton(text="Отключить", callback_data="ideas:off")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


def ideas_intervals() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=INTERVAL_LABELS[days], callback_data=f"ideas:interval:{days}")]
            for days in SELECTABLE_INTERVALS]
    rows.append([InlineKeyboardButton(text="Назад", callback_data="ideas:card")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def create_button(user: User) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text="Создать первую книгу" if user.gift_available else "Создать книгу",
        web_app=WebAppInfo(url=get_settings().mini_app_url),
    )


def create_markup(user: User) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[create_button(user)]])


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
    if not get_settings().payments_enabled:
        return "Баланс\nСоздание книг сейчас доступно без списания баланса."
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
        "🎁 Первая мини-книга из 4 страниц — в подарок каждому новому. Добавьте имя и фото ребёнка, выберите тему, "
        "а мы пришлём сюда книгу с иллюстрациями в PDF."
        if user.gift_available else
        "Можно придумать приключение перед сном или рассказать о том, что сейчас волнует ребёнка."
    )
    await message.answer(invitation, reply_markup=create_markup(user))


async def on_balance(message: Message) -> None:
    if message.from_user is None:
        return
    user = await remember_user(message.from_user)
    markup = None
    if get_settings().payments_enabled:
        markup = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"{size} книг" if size != 1 else "1 книга", callback_data=f"buy:{size}")
            for size in (1, 5, 10)
        ]])
    await show_menu(message, user, balance_text(user), markup)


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
    if message.text == BALANCE:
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
            await show_menu(message, user, home_text(user))


async def on_ideas(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    data = callback.data or ""
    if data in ("ideas:intervals", "ideas:dates", "ideas:on") or data.startswith(("ideas:week:", "ideas:date:")):
        user = await remember_user(callback.from_user)
        await show_menu(callback.message, user, "Как часто присылать идеи?\n\nЕсли выберете «Каждый день», начнём завтра.", ideas_intervals())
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
            await callback.answer("Интервал недоступен", show_alert=True)
            return
    elif data != "ideas:off":
        await callback.answer()
        return
    selected = datetime.now(ZoneInfo(get_settings().suggestion_timezone)).date() + timedelta(days=interval) if interval else None
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
        if user is None:
            await callback.answer("Сначала откройте меню", show_alert=True)
            return
        user.ideas_enabled = selected is not None
        user.ideas_date = selected
        user.ideas_interval_days = interval
        enabled = user.ideas_enabled
        await session.commit()
    user = await remember_user(callback.from_user)
    await show_menu(callback.message, user, *ideas_card(enabled, selected, interval))
    await callback.answer("Рассылка включена" if enabled else "Рассылка отключена")


async def show_books(message: Message, user: User, page: int) -> None:
    async with SessionLocal() as session:
        books = await list_done_books(session, user.telegram_user_id)
    if not books:
        await show_menu(message, user, "Здесь появятся ваши готовые книги.", create_markup(user))
        return
    size = 5
    page = max(0, min(page, (len(books) - 1) // size))
    rows = [[InlineKeyboardButton(text=book_title(book)[:60], callback_data=f"book:{book.id}")]
            for book in books[page * size:(page + 1) * size]]
    nav = []
    if page:
        nav.append(InlineKeyboardButton(text="‹ Назад", callback_data=f"books:{page - 1}"))
    if (page + 1) * size < len(books):
        nav.append(InlineKeyboardButton(text="Дальше ›", callback_data=f"books:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([create_button(user)])
    await show_menu(message, user, f"Мои книги · {page + 1}/{(len(books) + size - 1) // size}\nВыберите книгу, чтобы получить PDF.",
                    InlineKeyboardMarkup(inline_keyboard=rows))


async def on_book_navigation(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None or not callback.data:
        await callback.answer()
        return
    user = await remember_user(callback.from_user)
    kind, value = callback.data.split(":", 1)
    if kind == "books":
        await show_books(callback.message, user, int(value))
        await callback.answer()
        return
    async with SessionLocal() as session:
        order = await get_order_for_user(session, uuid.UUID(value), user.telegram_user_id)
        if order is None:
            await callback.answer("Книга не найдена", show_alert=True)
            return
        try:
            await resend_book(order)
        except Exception:
            logger.exception("Book resend failed")
            await callback.answer("Не удалось отправить книгу. Попробуйте ещё раз.", show_alert=True)
            return
    await callback.answer("Книга отправлена в чат")


async def enqueue_video(order_id: uuid.UUID, user_id: int) -> bool:
    from redis.asyncio import Redis
    from app.worker.celery_app import celery_app

    async with Redis.from_url(get_settings().celery_broker_url, socket_timeout=3) as redis:
        key = f"book-video:{order_id}:requested"
        if not await redis.set(key, "1", nx=True, ex=1800):
            return False
        # Publish only after we have the message ID. A cached video can arrive immediately.
        status_id = None
        try:
            status = await api_call("sendMessage", {
                "chat_id": user_id,
                "text": "🎬 Готовлю видео с озвучкой…\nЧат можно закрыть. Готовое видео придёт сюда.",
                "disable_notification": True,
            }, timeout=3)
            if status.get("ok"):
                status_id = status["result"]["message_id"]
            await asyncio.to_thread(
                celery_app.send_task, "app.worker.tasks.send_video_task",
                args=[str(order_id), user_id, status_id], retry=False,
            )
        except Exception:
            await redis.delete(key)
            if status_id:
                await delete_message(user_id, status_id)
            raise
    return True


async def on_book_video(callback: CallbackQuery) -> None:
    settings = get_settings()
    if not settings.book_video_enabled or not settings.narration_key:
        await callback.answer("Озвучка сейчас недоступна", show_alert=True)
        return
    try:
        order_id = uuid.UUID((callback.data or "").removeprefix("video:"))
    except ValueError:
        await callback.answer("Книга не найдена", show_alert=True)
        return
    user_id = callback.from_user.id
    async with SessionLocal() as session:
        order = await get_order_for_user(session, order_id, user_id)
        if not order or order.status != OrderStatus.done or not (order.story_json or {}).get("pages"):
            await callback.answer("Книга недоступна", show_alert=True)
            return
    try:
        queued = await enqueue_video(order_id, user_id)
    except Exception:
        logger.exception("Could not enqueue video order=%s", order_id)
        await callback.answer("Не удалось запустить озвучку. Попробуйте позже.", show_alert=True)
        return
    await callback.answer("Готовлю видео. Пришлю его в чат" if queued else "Видео уже готовится")


async def on_balance_click(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    user = await remember_user(callback.from_user)
    await show_menu(callback.message, user, balance_text(user))
    await callback.answer()


async def on_link_click(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    user = await remember_user(callback.from_user)
    await show_menu(callback.message, user, invite_text(user), invite_markup(user), parse_mode="Markdown")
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
    await show_menu(callback.message, user, "Оплата отмечена.\n" + balance_text(user))
    await callback.answer("Оплата отмечена")
    if referrer_id is not None:
        try:
            bonus = settings.referral_bonus_books
            await send_text(
                telegram_user_id=referrer_id,
                text=(
                    "*По вашей ссылке оплатили пакет.*\n"
                    f"На баланс начислено *{bonus} {book_word(bonus)}*."
                ),
                parse_mode="Markdown",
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
    dp.message.register(on_navigation, F.chat.type == "private", F.text.in_({CREATE, BOOKS, BALANCE, INVITE, IDEAS, MENU}))
    dp.callback_query.register(on_ideas, F.data.startswith("ideas:"))
    dp.callback_query.register(on_book_navigation, F.data.startswith("books:"))
    dp.callback_query.register(on_book_navigation, F.data.startswith("book:"))
    dp.callback_query.register(on_book_video, F.data.startswith("video:"))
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
