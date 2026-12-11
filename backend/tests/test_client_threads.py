import unittest

from app.bot_notify import thread_missing
from app.client_threads import (
    GENERAL_TOPIC_ID,
    PROBLEM_MARK,
    SUGGESTION_MARK,
    is_from_bot,
    payload_from_message,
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
    def test_suggestion_mark(self) -> None:
        self.assertEqual(topic_title({"username": "Ann"}, 1, suggestion=True), f"{SUGGESTION_MARK} @Ann")

    def test_problem_mark(self) -> None:
        self.assertEqual(topic_title({"username": "Ann"}, 1, problem=True), f"{PROBLEM_MARK} @Ann")

    def test_both_marks_stay(self) -> None:
        title = topic_title({"username": "Ann"}, 1, problem=True, suggestion=True)
        self.assertEqual(title, f"{PROBLEM_MARK}{SUGGESTION_MARK} @Ann")

    def test_plain_name_has_no_mark(self) -> None:
        self.assertEqual(topic_title({"username": "Ann"}, 1), "@Ann")

    def test_marked_name_stays_within_limit(self) -> None:
        title = topic_title({"first_name": "А" * 200}, 1, problem=True, suggestion=True)
        self.assertLessEqual(len(title), 128)
        self.assertTrue(title.startswith(f"{PROBLEM_MARK}{SUGGESTION_MARK} "))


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

    def test_other_errors_are_not_a_dead_topic(self) -> None:
        self.assertFalse(thread_missing({"description": "chat not found"}))
        self.assertFalse(thread_missing({}))


if __name__ == "__main__":
    unittest.main()
