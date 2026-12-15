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
from app.bot_notify import send_text  # noqa: E402
from app.characters_service import upsert_user  # noqa: E402
from app.client_threads import relay_client_message, relay_manager_message, sync_topic_icons  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import SessionLocal, ensure_schema  # noqa: E402
from app.models import User  # noqa: E402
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
            [KeyboardButton(text=CREATE), KeyboardButton(text=BOOKS)],
            [KeyboardButton(text=BALANCE), KeyboardButton(text=INVITE)],
            [KeyboardButton(text=IDEAS)],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


async def show_menu(message: Message, user: User, text: str, markup=None) -> None:
    """Keep one editable bot card per private chat across restarts."""
    async with SessionLocal() as session:
        saved = await session.get(User, user.telegram_user_id)
        if saved is None:
            return
        if saved.bot_menu_message_id:
            try:
                await message.bot.edit_message_text(
                    chat_id=message.chat.id, message_id=saved.bot_menu_message_id,
                    text=text, reply_markup=markup,
                )
                return
            except TelegramBadRequest as exc:
                if "message is not modified" in str(exc).lower():
                    return
        sent = await message.answer(text, reply_markup=markup)
        saved.bot_menu_message_id = sent.message_id
        await session.commit()


def home_text(user: User) -> str:
    gift = "\nВам доступна подарочная мини-книга." if user.gift_available else ""
    if not get_settings().payments_enabled:
        return "Ваши книги\nВыберите раздел на клавиатуре." + gift
    return f"Ваши книги\nДоступно для создания: {user.books_balance}" + gift


def invite_text(user: User) -> str:
    settings = get_settings()
    explanation = "Поделитесь своей ссылкой с другом."
    if settings.payments_enabled:
        explanation += (
            f" После его первой оплаты вы получите бонус на {settings.referral_bonus_books} "
            f"{book_word(settings.referral_bonus_books)}."
        )
    return f"Пригласить друга\n\n{explanation}\n\n{link_for(user)}"


def book_word(count: int) -> str:
    if 11 <= count % 100 <= 14:
        return "книг"
    return {1: "книгу", 2: "книги", 3: "книги", 4: "книги"}.get(count % 10, "книг")


def ideas_card(enabled: bool, scheduled: date | None = None) -> tuple[str, InlineKeyboardMarkup]:
    text = "Идеи для книг\n\nВыберите день, когда прислать следующую идею. Мы подберём её с учётом ваших книг."
    if enabled:
        if scheduled:
            text += f"\n\nСледующая идея {scheduled:%d.%m.%Y}."
    rows = [[InlineKeyboardButton(text="Выбрать дату", callback_data="ideas:dates")]]
    if enabled:
        rows.append([InlineKeyboardButton(text="Отключить", callback_data="ideas:off")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


def ideas_today() -> date:
    return datetime.now(ZoneInfo(get_settings().suggestion_timezone)).date()


def ideas_dates(offset: int = 0) -> InlineKeyboardMarkup:
    first = ideas_today() + timedelta(days=1 + offset)
    rows = []
    for day in range(7):
        selected = first + timedelta(days=day)
        rows.append([InlineKeyboardButton(text=selected.strftime("%d.%m.%Y"),
                                          callback_data=f"ideas:date:{selected.isoformat()}")])
    if offset < 21:
        rows.append([InlineKeyboardButton(text="Следующая неделя ›", callback_data=f"ideas:week:{offset + 7}")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data="ideas:card")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def create_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Открыть редактор книги", web_app=WebAppInfo(url=get_settings().mini_app_url))
    ]])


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
        "🎁 Для вас подарок — персональная мини-книга, где ваш ребёнок станет главным героем. "
        "Выберите «Создать книгу», чтобы начать."
        if user.gift_available else
        "Привет! Здесь рождаются истории, в которых ваш ребёнок — главный герой. "
        "Выберите нужный раздел на клавиатуре."
    )
    await message.answer(
        greeting,
        reply_markup=navigation_keyboard(),
    )
    await show_menu(message, user, home_text(user))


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
    await show_menu(message, user, invite_text(user))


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
            await show_menu(message, user, title, create_markup())
        elif message.text == BOOKS:
            await show_books(message, user, 0)
        elif message.text == IDEAS:
            await show_menu(message, user, *ideas_card(user.ideas_enabled, user.ideas_date))
        else:
            await show_menu(message, user, home_text(user))


async def on_ideas(callback: CallbackQuery) -> None:
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return
    data = callback.data or ""
    if data == "ideas:dates" or data.startswith("ideas:week:"):
        offset = 0
        if data.startswith("ideas:week:"):
            try:
                offset = int(data.rsplit(":", 1)[1])
            except ValueError:
                await callback.answer("Дата недоступна", show_alert=True)
                return
        if offset not in (0, 7, 14, 21):
            await callback.answer("Дата недоступна", show_alert=True)
            return
        user = await remember_user(callback.from_user)
        await show_menu(callback.message, user, "Когда прислать идею?", ideas_dates(offset))
        await callback.answer()
        return
    if data == "ideas:card":
        user = await remember_user(callback.from_user)
        await show_menu(callback.message, user, *ideas_card(user.ideas_enabled, user.ideas_date))
        await callback.answer()
        return
    selected = None
    if data.startswith("ideas:date:"):
        try:
            selected = date.fromisoformat(data.removeprefix("ideas:date:"))
        except ValueError:
            pass
        if selected is None or not 1 <= (selected - ideas_today()).days <= 28:
            await callback.answer("Выберите будущую дату", show_alert=True)
            return
    elif data not in ("ideas:on", "ideas:off"):
        await callback.answer()
        return
    elif data == "ideas:on":
        user = await remember_user(callback.from_user)
        await show_menu(callback.message, user, "Когда прислать идею?", ideas_dates())
        await callback.answer()
        return
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
        if user is None:
            await callback.answer("Сначала откройте меню", show_alert=True)
            return
        user.ideas_enabled = selected is not None
        user.ideas_date = selected
        enabled = user.ideas_enabled
        await session.commit()
    user = await remember_user(callback.from_user)
    await show_menu(callback.message, user, *ideas_card(enabled, selected))
    await callback.answer(f"Идея запланирована на {selected:%d.%m.%Y}" if enabled else "Отправка отключена")


async def show_books(message: Message, user: User, page: int) -> None:
    async with SessionLocal() as session:
        books = await list_done_books(session, user.telegram_user_id)
    if not books:
        await show_menu(message, user, "Готовых книг пока нет. Чтобы начать, нажмите «Создать книгу».")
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
    await show_menu(callback.message, user, invite_text(user))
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
            await send_text(
                telegram_user_id=referrer_id,
                text=(
                    "По вашей ссылке оплатили пакет. "
                    f"На баланс начислено {settings.referral_bonus_books} "
                    f"{book_word(settings.referral_bonus_books)}."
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
    dp.message.register(on_navigation, F.chat.type == "private", F.text.in_({CREATE, BOOKS, BALANCE, INVITE, IDEAS, MENU}))
    dp.callback_query.register(on_ideas, F.data.startswith("ideas:"))
    dp.callback_query.register(on_book_navigation, F.data.startswith("books:"))
    dp.callback_query.register(on_book_navigation, F.data.startswith("book:"))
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
