import unittest

from app.broadcast.rate_limit import is_rate_limited, retry_after_seconds


class BroadcastRateLimitTests(unittest.TestCase):
    def test_retry_after_from_parameters(self) -> None:
        body = {"ok": False, "error_code": 429, "parameters": {"retry_after": 3}}
        self.assertTrue(is_rate_limited(body))
        self.assertEqual(retry_after_seconds(body), 3.0)

    def test_not_rate_limited(self) -> None:
        body = {"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"}
        self.assertFalse(is_rate_limited(body))


if __name__ == "__main__":
    unittest.main()