from urllib.parse import urlsplit

from aiogram.types import (
    CopyTextButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from app.commerce.billing import referral_link
from app.config import get_settings
from app.idea_schedule import INTERVAL_LABELS, SELECTABLE_INTERVALS
from app.models import User
from bot import runtime
from bot.texts import (
    BALANCE,
    BOOKS,
    BTN_BACK,
    BTN_BROADCAST_CANCEL,
    BTN_BROADCAST_EDIT_MEDIA,
    BTN_BROADCAST_EDIT_TEXT,
    BTN_BROADCAST_REMOVE_MEDIA,
    BTN_BROADCAST_SEND,
    BTN_COPY_LINK,
    CREATE,
    IDEAS,
    INVITE,
    MENU,
    OLD_BALANCE,
    create_button_label,
)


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
        text=create_button_label(gift_available=user.gift_available),
        web_app=WebAppInfo(url=get_settings().mini_app_url),
    )


def create_markup(user: User) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[create_button(user)]])


def ideas_intervals() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=INTERVAL_LABELS[days], callback_data=f"ideas:interval:{days}")]
            for days in SELECTABLE_INTERVALS]
    rows.append([InlineKeyboardButton(text=BTN_BACK, callback_data="ideas:card")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def invite_markup(user: User) -> InlineKeyboardMarkup | None:
    link = referral_link(user.referral_code, runtime.BOT_USERNAME)
    if not link:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=BTN_COPY_LINK, copy_text=CopyTextButton(text=link)),
    ]])


def app_button(label: str, section: str) -> InlineKeyboardButton:
    url = urlsplit(get_settings().mini_app_url)
    query = "&".join(filter(None, (url.query, f"{section}=1")))
    return InlineKeyboardButton(text=label, web_app=WebAppInfo(url=url._replace(query=query).geturl()))


def broadcast_preview_keyboard(*, has_media: bool) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text=BTN_BROADCAST_EDIT_TEXT, callback_data="broadcast:edit_text"),
            InlineKeyboardButton(text=BTN_BROADCAST_EDIT_MEDIA, callback_data="broadcast:edit_media"),
        ],
    ]
    if has_media:
        rows.append([InlineKeyboardButton(text=BTN_BROADCAST_REMOVE_MEDIA, callback_data="broadcast:remove_media")])
    rows.append([
        InlineKeyboardButton(text=BTN_BROADCAST_SEND, callback_data="broadcast:send"),
        InlineKeyboardButton(text=BTN_BROADCAST_CANCEL, callback_data="broadcast:cancel"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)
