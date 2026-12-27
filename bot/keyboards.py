from urllib.parse import urlsplit

from aiogram.types import (
    CopyTextButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from app.billing import referral_link
from app.config import get_settings
from app.idea_schedule import INTERVAL_LABELS, SELECTABLE_INTERVALS
from app.models import User
from bot import runtime

CREATE = "📖 Создать книгу"
BOOKS = "📚 Мои книги"
BALANCE = "💳 Баланс и тарифы"
OLD_BALANCE = "💳 Баланс"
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


def create_button(user: User) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text="Создать мини-книгу" if user.gift_available else "Создать книгу",
        web_app=WebAppInfo(url=get_settings().mini_app_url),
    )


def create_markup(user: User) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[create_button(user)]])


def ideas_intervals() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=INTERVAL_LABELS[days], callback_data=f"ideas:interval:{days}")]
            for days in SELECTABLE_INTERVALS]
    rows.append([InlineKeyboardButton(text="Назад", callback_data="ideas:card")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def invite_markup(user: User) -> InlineKeyboardMarkup | None:
    link = referral_link(user.referral_code, runtime.BOT_USERNAME)
    if not link:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Скопировать ссылку", copy_text=CopyTextButton(text=link)),
    ]])


def app_button(label: str, section: str) -> InlineKeyboardButton:
    url = urlsplit(get_settings().mini_app_url)
    query = "&".join(filter(None, (url.query, f"{section}=1")))
    return InlineKeyboardButton(text=label, web_app=WebAppInfo(url=url._replace(query=query).geturl()))
