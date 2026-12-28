import unittest
from unittest.mock import MagicMock, patch

from app.broadcast.audience import list_recipient_ids


class BroadcastAudienceTests(unittest.TestCase):
    @patch("app.broadcast.audience.SyncSession")
    def test_list_recipient_ids(self, session_cls: MagicMock) -> None:
        session = session_cls.return_value.__enter__.return_value
        session.scalars.return_value.all.return_value = [1, 2, 3]
        self.assertEqual(list_recipient_ids(), [1, 2, 3])


if __name__ == "__main__":
    unittest.main()