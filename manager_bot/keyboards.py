from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from manager_bot.texts import (
    BTN_BROADCAST_CANCEL,
    BTN_BROADCAST_EDIT_MEDIA,
    BTN_BROADCAST_EDIT_TEXT,
    BTN_BROADCAST_REMOVE_MEDIA,
    BTN_BROADCAST_SEND,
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