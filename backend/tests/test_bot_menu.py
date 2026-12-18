import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.main import (
    BALANCE, BOOKS, IDEAS, INVITE, book_word, ideas_card, ideas_intervals, invite_markup, invite_text,
    navigation_keyboard, on_start,
)


class BotMenuTests(unittest.TestCase):
    def test_navigation_uses_persistent_reply_keyboard(self):
        keyboard = navigation_keyboard()
        self.assertTrue(keyboard.is_persistent)
        self.assertEqual(
            [[button.text for button in row] for row in keyboard.keyboard],
            [[BOOKS, BALANCE], [INVITE, IDEAS]],
        )
        self.assertTrue(all(button.web_app is None for row in keyboard.keyboard for button in row))

    def test_invite_explains_bonus_after_first_payment(self):
        with patch("bot.main.BOT_USERNAME", "book_bot"):
            user = SimpleNamespace(referral_code="abc")
            text = invite_text(user)
            markup = invite_markup(user)
        self.assertIn("*Пригласите друга*", text)
        self.assertIn("ещё не открывал бота", text)
        self.assertIn("*3 книги*", text)
        self.assertIn("`https://t.me/book_bot?start=ref_abc`", text)
        self.assertNotIn("мини-книг", text)
        self.assertEqual(markup.inline_keyboard[0][0].copy_text.text, "https://t.me/book_bot?start=ref_abc")

    def test_book_word(self):
        self.assertEqual([book_word(n) for n in (1, 3, 5, 11, 21)],
                         ["книгу", "книги", "книг", "книг", "книгу"])

    def test_interval_picker_offers_recurring_options_and_navigation(self):
        rows = ideas_intervals().inline_keyboard
        self.assertEqual([row[0].callback_data for row in rows[:-1]],
                         ["ideas:interval:1", "ideas:interval:3", "ideas:interval:7"])
        self.assertEqual(rows[-1][0].callback_data, "ideas:card")
        card, markup = ideas_card(True, date(2026, 12, 29), 14)
        self.assertIn("Раз в две недели", card)
        self.assertIn("29.12.2026", card)
        self.assertEqual(markup.inline_keyboard[-1][0].callback_data, "ideas:off")


class StartTests(unittest.IsolatedAsyncioTestCase):
    async def test_creation_stays_available_below_greeting(self):
        for gift, label in [(True, "Создать первую книгу"), (False, "Создать книгу")]:
            message = SimpleNamespace(text="/start", from_user=object(), answer=AsyncMock())
            with patch("bot.main.remember_user", return_value=SimpleNamespace(gift_available=gift)):
                await on_start(message)
            greeting, invitation = message.answer.await_args_list
            self.assertEqual(greeting.kwargs["reply_markup"], navigation_keyboard())
            button = invitation.kwargs["reply_markup"].inline_keyboard[0][0]
            self.assertEqual(button.text, label)
            self.assertIsNotNone(button.web_app)
            self.assertEqual("в подарок" in invitation.args[0], gift)
