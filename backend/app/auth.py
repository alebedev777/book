from fastapi import Form, Query

from app.config import get_settings
from app.telegram_auth import validate_init_data


def init_auth_form(init_data: str = Form(...)) -> dict:
    return validate_init_data(init_data, get_settings().bot_token)


def init_auth_query(init_data: str = Query(...)) -> dict:
    return validate_init_data(init_data, get_settings().bot_token)


def telegram_id_form(init_data: str = Form(...)) -> int:
    return init_auth_form(init_data)["telegram_user_id"]
