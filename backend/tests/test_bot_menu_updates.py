import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.main import show_menu


class MenuUpdateTests(unittest.IsolatedAsyncioTestCase):
    async def test_keyboard_navigation_replaces_old_card_at_bottom(self):
        user = SimpleNamespace(telegram_user_id=123, bot_menu_message_id=10)
        session = SimpleNamespace(get=AsyncMock(return_value=user), commit=AsyncMock())
        context = AsyncMock()
        context.__aenter__.return_value = session
        message = SimpleNamespace(
            from_user=SimpleNamespace(is_bot=False),
            chat=SimpleNamespace(id=123),
            answer=AsyncMock(return_value=SimpleNamespace(message_id=25)),
            bot=SimpleNamespace(edit_message_text=AsyncMock(), delete_message=AsyncMock()),
        )
        with patch("bot.menu.SessionLocal", return_value=context):
            await show_menu(message, user, "Баланс")
        message.answer.assert_awaited_once_with("Баланс", reply_markup=None, parse_mode="HTML")
        message.bot.edit_message_text.assert_not_awaited()
        message.bot.delete_message.assert_awaited_once_with(chat_id=123, message_id=10)
        self.assertEqual(user.bot_menu_message_id, 25)
        session.commit.assert_awaited_once()

    async def test_inline_navigation_edits_current_card(self):
        user = SimpleNamespace(telegram_user_id=123, bot_menu_message_id=10)
        session = SimpleNamespace(get=AsyncMock(return_value=user), commit=AsyncMock())
        context = AsyncMock()
        context.__aenter__.return_value = session
        message = SimpleNamespace(
            from_user=SimpleNamespace(is_bot=True),
            chat=SimpleNamespace(id=123),
            answer=AsyncMock(),
            bot=SimpleNamespace(edit_message_text=AsyncMock(), delete_message=AsyncMock()),
        )
        with patch("bot.menu.SessionLocal", return_value=context):
            await show_menu(message, user, "Идеи")
        message.bot.edit_message_text.assert_awaited_once_with(
            chat_id=123, message_id=10, text="Идеи", reply_markup=None, parse_mode="HTML",
        )
        message.answer.assert_not_awaited()
