from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from manager_bot.texts import (
    BTN_BROADCAST_CANCEL,
    BTN_BROADCAST_EDIT_MEDIA,
    BTN_BROADCAST_EDIT_TEXT,
    BTN_BROADCAST_REMOVE_MEDIA,
    BTN_BROADCAST_SEND,
    BTN_STATS_CANCEL,
    BTN_STATS_MONTH,
    BTN_STATS_ORDER,
    BTN_STATS_TODAY,
    BTN_STATS_USER,
    BTN_STATS_WEEK,
)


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


def stats_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=BTN_STATS_TODAY, callback_data="stats:today"),
                InlineKeyboardButton(text=BTN_STATS_WEEK, callback_data="stats:week"),
                InlineKeyboardButton(text=BTN_STATS_MONTH, callback_data="stats:month"),
            ],
            [
                InlineKeyboardButton(text=BTN_STATS_ORDER, callback_data="stats:order"),
                InlineKeyboardButton(text=BTN_STATS_USER, callback_data="stats:user"),
            ],
        ],
    )


def stats_cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=BTN_STATS_CANCEL, callback_data="stats:cancel")]],
    )