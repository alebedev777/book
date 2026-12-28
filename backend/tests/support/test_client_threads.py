import unittest

from app.telegram.notify import thread_missing
from app.support.threads import (
    GENERAL_TOPIC_ID,
    IDEA_ICON,
    MARK_PROBLEM,
    MARK_SUGGESTION,
    SUPPORT_ICON,
    action_mark,
    fallback_mark,
    is_from_bot,
    payload_from_message,
    topic_icon,
    topic_name,
    topic_title,
)


class TopicNameTests(unittest.TestCase):
    def test_username(self) -> None:
        self.assertEqual(topic_name({"username": "Ann"}, 1), "@Ann")

    def test_strips_at(self) -> None:
        self.assertEqual(topic_name({"username": "@ann_2"}, 1), "@ann_2")

    def test_invalid_username_uses_name(self) -> None:
        self.assertEqual(topic_name({"username": "bad name", "first_name": "Анна"}, 5), "Анна")

    def test_full_name(self) -> None:
        self.assertEqual(topic_name({"first_name": "Анна", "last_name": "Иванова"}, 5), "Анна Иванова")

    def test_fallback(self) -> None:
        self.assertEqual(topic_name({}, 9), "user_9")

    def test_long_name_is_clipped(self) -> None:
        self.assertEqual(len(topic_name({"first_name": "А" * 200}, 1)), 128)


class TopicTitleTests(unittest.TestCase):
    def test_name_has_no_emoji(self) -> None:
        self.assertEqual(topic_title({"username": "Ann"}, 1), "@Ann")

    def test_long_name_is_clipped(self) -> None:
        self.assertEqual(len(topic_title({"first_name": "А" * 200}, 1)), 128)

    def test_support_icon(self) -> None:
        self.assertEqual(action_mark(problem=True, suggestion=False), MARK_PROBLEM)
        self.assertEqual(topic_icon(MARK_PROBLEM), SUPPORT_ICON)

    def test_idea_icon(self) -> None:
        self.assertEqual(action_mark(problem=False, suggestion=True), MARK_SUGGESTION)
        self.assertEqual(topic_icon(MARK_SUGGESTION), IDEA_ICON)

    def test_latest_action_replaces_the_other(self) -> None:
        self.assertEqual(action_mark(problem=True, suggestion=False), MARK_PROBLEM)
        self.assertEqual(action_mark(problem=False, suggestion=True), MARK_SUGGESTION)

    def test_both_saved_flags_show_support(self) -> None:
        self.assertEqual(
            fallback_mark(topic_mark=None, reported_problem=True, sent_suggestion=True),
            MARK_PROBLEM,
        )

    def test_saved_mark_wins_over_old_flags(self) -> None:
        self.assertEqual(
            fallback_mark(topic_mark=MARK_SUGGESTION, reported_problem=True, sent_suggestion=True),
            MARK_SUGGESTION,
        )


class PayloadTests(unittest.TestCase):
    def test_text(self) -> None:
        self.assertEqual(payload_from_message({"text": "hi"}), ("sendMessage", {"text": "hi"}))

    def test_empty(self) -> None:
        self.assertIsNone(payload_from_message({}))

    def test_photo_uses_largest(self) -> None:
        method, payload = payload_from_message(
            {"photo": [{"file_id": "a"}, {"file_id": "b"}], "caption": "кадр"}
        )
        self.assertEqual(method, "sendPhoto")
        self.assertEqual(payload["photo"], "b")
        self.assertEqual(payload["caption"], "кадр")

    def test_voice(self) -> None:
        self.assertEqual(
            payload_from_message({"voice": {"file_id": "v"}}),
            ("sendVoice", {"voice": "v"}),
        )

    def test_document_before_text(self) -> None:
        method, payload = payload_from_message({"document": {"file_id": "d"}, "text": "ignored"})
        self.assertEqual(method, "sendDocument")
        self.assertEqual(payload["document"], "d")
        self.assertNotIn("caption", payload)


class BotMessageTests(unittest.TestCase):
    def test_from_bot(self) -> None:
        self.assertTrue(is_from_bot({"from": {"is_bot": True}}))

    def test_human(self) -> None:
        self.assertFalse(is_from_bot({"from": {"is_bot": False}, "text": "hi"}))

    def test_forwarded_from_bot(self) -> None:
        message = {"forward_origin": {"type": "user", "sender_user": {"is_bot": True}}}
        self.assertTrue(is_from_bot(message))

    def test_general_topic_is_not_a_client_thread(self) -> None:
        self.assertEqual(GENERAL_TOPIC_ID, 1)


class ThreadMissingTests(unittest.TestCase):
    def test_detects_deleted_topic(self) -> None:
        self.assertTrue(thread_missing({"description": "Bad Request: message thread not found"}))

    def test_invalid_topic_id_is_a_dead_topic(self) -> None:
        self.assertTrue(thread_missing({"description": "Bad Request: TOPIC_ID_INVALID"}))

    def test_other_errors_are_not_a_dead_topic(self) -> None:
        self.assertFalse(thread_missing({"description": "chat not found"}))
        self.assertFalse(thread_missing({}))


if __name__ == "__main__":
    unittest.main()
