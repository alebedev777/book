import unittest
from unittest.mock import patch

from app.broadcast.access import broadcast_allowed
from app.support.thread_topic import GENERAL_TOPIC_ID


class BroadcastAccessTests(unittest.TestCase):
    @patch("app.broadcast.access.manager_chat_id", return_value=-1001)
    @patch("app.broadcast.access.manager_admin_ids", return_value={42})
    @patch("app.broadcast.access.digest_thread_id", return_value=GENERAL_TOPIC_ID)
    def test_allowed_in_digest_thread(self, *_mocks) -> None:
        self.assertTrue(broadcast_allowed(42, -1001, GENERAL_TOPIC_ID))

    @patch("app.broadcast.access.manager_chat_id", return_value=-1001)
    @patch("app.broadcast.access.manager_admin_ids", return_value={42})
    @patch("app.broadcast.access.digest_thread_id", return_value=GENERAL_TOPIC_ID)
    def test_allowed_in_general_when_thread_id_missing(self, *_mocks) -> None:
        self.assertTrue(broadcast_allowed(42, -1001, None))

    @patch("app.broadcast.access.manager_chat_id", return_value=-1001)
    @patch("app.broadcast.access.manager_admin_ids", return_value={42})
    @patch("app.broadcast.access.digest_thread_id", return_value=GENERAL_TOPIC_ID)
    def test_denied_wrong_thread(self, *_mocks) -> None:
        self.assertFalse(broadcast_allowed(42, -1001, 99))

    @patch("app.broadcast.access.manager_chat_id", return_value=-1001)
    @patch("app.broadcast.access.manager_admin_ids", return_value={42})
    @patch("app.broadcast.access.digest_thread_id", return_value=GENERAL_TOPIC_ID)
    def test_denied_non_admin(self, *_mocks) -> None:
        self.assertFalse(broadcast_allowed(7, -1001, GENERAL_TOPIC_ID))


if __name__ == "__main__":
    unittest.main()