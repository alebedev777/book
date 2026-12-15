import hashlib
import hmac
import json
import time
import unittest
from urllib.parse import urlencode

from fastapi import HTTPException

from app.telegram_auth import validate_init_data


TOKEN = "123:token"


def signed_init_data(*, auth_date: int | None = None, extra: str = "") -> str:
    values = {
        "user": json.dumps({"id": 42, "first_name": "Анна"}, ensure_ascii=False, separators=(",", ":")),
    }
    if auth_date is not None:
        values["auth_date"] = str(auth_date)
    check = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    values["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    encoded = urlencode(values)
    return f"{encoded}&{extra}" if extra else encoded


class TelegramAuthTests(unittest.TestCase):
    def test_valid_data_keeps_decoded_user_json(self):
        result = validate_init_data(signed_init_data(auth_date=int(time.time())), TOKEN)
        self.assertEqual(result["telegram_user_id"], 42)

    def test_missing_auth_date_is_rejected(self):
        with self.assertRaises(HTTPException):
            validate_init_data(signed_init_data(), TOKEN)

    def test_duplicate_fields_are_rejected(self):
        with self.assertRaises(HTTPException):
            validate_init_data(signed_init_data(auth_date=int(time.time()), extra="user=other"), TOKEN)

    def test_signature_is_not_part_of_hmac_check(self):
        result = validate_init_data(
            signed_init_data(auth_date=int(time.time()), extra="signature=abc"), TOKEN
        )
        self.assertEqual(result["telegram_user_id"], 42)

    def test_future_auth_date_is_rejected(self):
        with self.assertRaises(HTTPException):
            validate_init_data(signed_init_data(auth_date=int(time.time()) + 61), TOKEN)
