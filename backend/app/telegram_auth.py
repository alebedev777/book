import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from fastapi import HTTPException, status


_DEV_HASH = "dev-local-preview"


def _user_from_pairs(pairs: dict) -> dict:
    user_raw = pairs.get("user")
    if not user_raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User missing in init data")

    user = json.loads(user_raw)
    if "first_name" not in user and user.get("firstName"):
        user["first_name"] = user["firstName"]
    if "last_name" not in user and user.get("lastName"):
        user["last_name"] = user["lastName"]
    if "photo_url" not in user and user.get("photoUrl"):
        user["photo_url"] = user["photoUrl"]
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user")
    return {"telegram_user_id": int(user_id), "user": user}


def validate_init_data(init_data: str, bot_token: str, max_age_seconds: int = 86400) -> dict:
    """Validate Telegram WebApp initData per official spec."""
    if not init_data:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

    try:
        raw_pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid init data") from exc
    keys = [key for key, _ in raw_pairs]
    if len(keys) != len(set(keys)):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid init data")
    pairs = dict(raw_pairs)
    received_hash = pairs.pop("hash", None)
    if received_hash == _DEV_HASH and not bot_token:
        return _user_from_pairs(pairs)
    if not bot_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    if not received_hash:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid init data")

    pairs.pop("signature", None)
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(computed_hash, received_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid init data signature")

    try:
        auth_date = int(pairs["auth_date"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid init data time") from exc
    age = time.time() - auth_date
    if age > max_age_seconds or age < -60:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Init data expired")

    return _user_from_pairs(pairs)
