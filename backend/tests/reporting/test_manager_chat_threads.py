import unittest

from app.reporting.manager_chat import outbound_thread_id, thread_matches_digest
from app.support.thread_topic import GENERAL_TOPIC_ID


class DigestThreadMatchTests(unittest.TestCase):
    def test_general_accepts_topic_one_and_none(self) -> None:
        self.assertTrue(thread_matches_digest(None, digest=GENERAL_TOPIC_ID))
        self.assertTrue(thread_matches_digest(1, digest=GENERAL_TOPIC_ID))

    def test_general_rejects_other_topics(self) -> None:
        self.assertFalse(thread_matches_digest(99, digest=GENERAL_TOPIC_ID))

    def test_named_topic_requires_exact_id(self) -> None:
        self.assertTrue(thread_matches_digest(42, digest=42))
        self.assertFalse(thread_matches_digest(None, digest=42))


    def test_outbound_general_omits_thread(self) -> None:
        self.assertIsNone(outbound_thread_id(0))

    def test_outbound_named_topic(self) -> None:
        self.assertEqual(outbound_thread_id(42), 42)


if __name__ == "__main__":
    unittest.main()