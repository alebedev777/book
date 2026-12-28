import unittest
from unittest.mock import patch

from manager_bot.handlers.stats import _allowed


class ManagerStatsAccessTests(unittest.TestCase):
    @patch("manager_bot.handlers.stats.manager_chat_id", return_value=-1001)
    @patch("manager_bot.handlers.stats.manager_admin_ids", return_value={42})
    @patch("manager_bot.handlers.stats.get_settings")
    def test_allowed_in_manager_group(self, settings_mock, *_mocks) -> None:
        settings_mock.return_value.feedback_chat_id = 0
        self.assertTrue(_allowed(42, -1001))

    @patch("manager_bot.handlers.stats.manager_chat_id", return_value=-1001)
    @patch("manager_bot.handlers.stats.manager_admin_ids", return_value={42})
    @patch("manager_bot.handlers.stats.get_settings")
    def test_denied_private_chat(self, settings_mock, *_mocks) -> None:
        settings_mock.return_value.feedback_chat_id = 0
        self.assertFalse(_allowed(42, 42))


if __name__ == "__main__":
    unittest.main()