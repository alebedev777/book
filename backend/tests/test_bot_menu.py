import unittest
from datetime import date
from unittest.mock import patch

from bot.main import (
    BALANCE, BOOKS, CREATE, IDEAS, INVITE, book_word, ideas_card, ideas_dates, navigation_keyboard,
)


class BotMenuTests(unittest.TestCase):
    def test_navigation_uses_persistent_reply_keyboard(self):
        keyboard = navigation_keyboard()
        self.assertTrue(keyboard.is_persistent)
        self.assertEqual(
            [[button.text for button in row] for row in keyboard.keyboard],
            [[CREATE, BOOKS], [BALANCE, INVITE], [IDEAS]],
        )
        self.assertTrue(all(button.web_app is None for row in keyboard.keyboard for button in row))

    def test_book_word(self):
        self.assertEqual([book_word(n) for n in (1, 3, 5, 11, 21)],
                         ["книгу", "книги", "книг", "книг", "книгу"])

    @patch("bot.main.ideas_today", return_value=date(2026, 12, 15))
    def test_date_picker_offers_future_dates_and_navigation(self, _today):
        rows = ideas_dates().inline_keyboard
        self.assertEqual(rows[0][0].callback_data, "ideas:date:2026-12-16")
        self.assertEqual(rows[-2][0].callback_data, "ideas:week:7")
        self.assertEqual(rows[-1][0].callback_data, "ideas:card")
        self.assertIn("16.12.2026", ideas_card(True, date(2026, 12, 16))[0])
