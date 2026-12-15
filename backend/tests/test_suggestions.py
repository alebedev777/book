import unittest
from datetime import UTC, datetime, timedelta

from app.suggestions import suggestion_due, suggestion_text


class SuggestionsTests(unittest.TestCase):
    def test_weekly_interval(self):
        now = datetime.now(UTC)
        self.assertTrue(suggestion_due(None, now))
        self.assertFalse(suggestion_due(now - timedelta(days=6), now))
        self.assertTrue(suggestion_due(now - timedelta(days=7), now))

    def test_idea_has_no_purchase_pitch(self):
        self.assertEqual(suggestion_text("Лес", "Новая тема"), "Идея для книги\n\nЛес\n\nНовая тема")
