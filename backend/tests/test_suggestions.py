import unittest
from datetime import date, timedelta

from app.suggestions import suggestion_due, suggestion_text


class SuggestionsTests(unittest.TestCase):
    def test_only_scheduled_dates_are_due(self):
        today = date(2026, 12, 15)
        self.assertFalse(suggestion_due(None, today))
        self.assertFalse(suggestion_due(today + timedelta(days=1), today))
        self.assertTrue(suggestion_due(today, today))
        self.assertTrue(suggestion_due(today - timedelta(days=1), today))

    def test_idea_has_no_purchase_pitch(self):
        self.assertEqual(suggestion_text("Лес", "Новая тема"), "Идея для книги\n\nЛес\n\nНовая тема")
