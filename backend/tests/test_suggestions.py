import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from app.insights import propose_topic
from app.suggestions import _suggest_one, suggestion_due, suggestion_text


class SuggestionsTests(unittest.TestCase):
    def test_without_history_each_idea_has_a_conversation_question(self):
        profile = SimpleNamespace(summary="", last_suggestion_text=None)
        topic, question = propose_topic(profile, "")
        profile.last_suggestion_text = topic
        next_topic, next_question = propose_topic(profile, "")
        self.assertNotEqual(topic, next_topic)
        self.assertTrue(question.endswith("?") and next_question.endswith("?"))

    def test_only_scheduled_dates_are_due(self):
        today = date(2026, 12, 15)
        self.assertFalse(suggestion_due(None, today))
        self.assertFalse(suggestion_due(today + timedelta(days=1), today))
        self.assertTrue(suggestion_due(today, today))
        self.assertTrue(suggestion_due(today - timedelta(days=1), today))

    def test_idea_has_no_purchase_pitch(self):
        self.assertEqual(suggestion_text("Лес", "Новая тема"), "Идея для книги\n\nЛес\n\nНовая тема")

    @patch("app.suggestions.send_text_sync")
    @patch("app.suggestions.propose_topic", return_value=("Лес", "Новая тема"))
    @patch("app.suggestions.refresh_profile")
    @patch("app.suggestions.SyncSession")
    def test_sent_idea_reschedules_recurring_subscription(self, factory, refresh, _propose, send):
        from datetime import datetime

        tz = ZoneInfo("Europe/Moscow")
        today = datetime.now(tz).date()
        session = factory.return_value.__enter__.return_value
        refresh.return_value = SimpleNamespace()
        session.scalar.return_value = "Маша"
        for days in (1, 3, 7, 14, 30):
            with self.subTest(days=days):
                user = SimpleNamespace(ideas_enabled=True, ideas_date=today, ideas_interval_days=days)
                session.get.return_value = user
                self.assertTrue(_suggest_one(123, tz))
                self.assertTrue(user.ideas_enabled)
                self.assertEqual(user.ideas_date, today + timedelta(days=days))
        self.assertEqual(send.call_count, 5)
        self.assertEqual(session.commit.call_count, 5)
