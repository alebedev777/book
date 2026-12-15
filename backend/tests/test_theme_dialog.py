import unittest
from unittest.mock import patch

from app.theme_dialog import MAX_QUESTIONS, _fallback, _transcript, clip_history, reply_theme


class ThemeDialogTests(unittest.TestCase):
    def test_fallback_collects_situation_reaction_and_goal(self):
        self.assertIn("что именно случилось", _fallback(1).lower())
        self.assertIn("почувствовал", _fallback(2).lower())
        self.assertIn("изменения", _fallback(3).lower())

    def test_transcript_keeps_roles_and_clips_oldest_content(self):
        messages = [("user", "Случилось это."), ("assistant", "Что почувствовал ребёнок?")]
        transcript = _transcript(messages)
        self.assertIn("Родитель: Случилось это.", transcript)
        self.assertIn("Помощник: Что почувствовал ребёнок?", transcript)

    def test_empty_api_key_uses_interview_fallback(self):
        settings = type("Settings", (), {"openai_api_key": ""})()
        with patch("app.theme_dialog.get_settings", return_value=settings):
            self.assertIn("что именно случилось", reply_theme([("user", "Боюсь")]).lower())

    def test_interview_stops_after_three_questions_without_another_model_call(self):
        settings = type("Settings", (), {"openai_api_key": "configured"})()
        messages = [("user", "Случай")]
        messages.extend(("assistant", f"Вопрос {index}") for index in range(MAX_QUESTIONS))
        with patch("app.theme_dialog.get_settings", return_value=settings), patch(
            "app.theme_dialog.complete_json"
        ) as complete:
            self.assertIn("фактуры достаточно", reply_theme(messages).lower())
            complete.assert_not_called()

    def test_history_is_limited_to_recent_nonempty_messages(self):
        messages = [("user", "")]
        messages.extend(("user", str(index)) for index in range(20))
        self.assertEqual(len(clip_history(messages)), 12)
        self.assertEqual(clip_history(messages)[-1], ("user", "19"))

