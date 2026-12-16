import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.main import (
    BALANCE, BOOKS, IDEAS, INVITE, book_word, ideas_card, ideas_intervals, invite_text, navigation_keyboard, on_start,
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

    @patch("bot.main.BOT_USERNAME", "books_bot")
    @patch("bot.main.get_settings")
    def test_invitation_distinguishes_gift_and_purchase_bonus(self, settings):
        user = SimpleNamespace(referral_code="abc")
        for enabled, bonus in [(False, 3), (True, 0), (True, 1), (True, 3)]:
            settings.return_value = SimpleNamespace(payments_enabled=enabled, referral_bonus_books=bonus)
            text = invite_text(user)
            self.assertIn("мини-книгу", text)
            self.assertIn("https://t.me/books_bot?start=ref_abc", text)
            if enabled and bonus:
                self.assertIn("после первой оплаты", text.lower())
                self.assertIn(f"{bonus} {book_word(bonus)}", text)
            else:
                self.assertNotIn("оплаты", text)
                self.assertNotIn("баланс", text)

    def test_ideas_preview_is_opt_in(self):
        text, markup = ideas_card(False)
        self.assertIn("Спросите ребёнка", text)
        self.assertIn("бесплатно", text)
        self.assertEqual(markup.inline_keyboard[0][0].callback_data, "ideas:intervals")
        self.assertEqual(len(markup.inline_keyboard), 1)
        self.assertNotIn("Спросите ребёнка", ideas_card(True, interval=3)[0])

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
