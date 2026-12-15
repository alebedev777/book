import unittest
from datetime import date

from bot.main import (
    BALANCE, BOOKS, CREATE, IDEAS, INVITE, book_word, ideas_card, ideas_intervals, navigation_keyboard,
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

    def test_interval_picker_offers_recurring_options_and_navigation(self):
        rows = ideas_intervals().inline_keyboard
        self.assertEqual([row[0].callback_data for row in rows[:-1]],
                         ["ideas:interval:7", "ideas:interval:14", "ideas:interval:30"])
        self.assertEqual(rows[-1][0].callback_data, "ideas:card")
        card, markup = ideas_card(True, date(2026, 12, 29), 14)
        self.assertIn("Раз в две недели", card)
        self.assertIn("29.12.2026", card)
        self.assertEqual(markup.inline_keyboard[-1][0].callback_data, "ideas:off")
