import json

from fastapi import APIRouter, Form, HTTPException, status
from pydantic import BaseModel

from app.config import get_settings
from app.model_profile import models_for, use_models
from app.telegram_auth import validate_init_data
from app.theme_dialog import clip_history, reply_theme

router = APIRouter(prefix="/api", tags=["theme"])


class ThemeDialogOut(BaseModel):
    reply: str


def _history(raw: str) -> list[tuple[str, str]]:
    try:
        parsed = json.loads(raw or "[]")
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Не получилось разобрать историю.") from exc
    if not isinstance(parsed, list):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Не получилось разобрать историю.")
    items: list[tuple[str, str]] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "")
        content = str(item.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            items.append((role, content))
    return clip_history(items)


@router.post("/theme-dialog", response_model=ThemeDialogOut)
async def post_theme_dialog(
    init_data: str = Form(...),
    messages: str = Form("[]"),
    source: str = Form(""),
) -> ThemeDialogOut:
    settings = get_settings()
    validate_init_data(init_data, settings.bot_token)
    history = _history(messages)
    try:
        with use_models(models_for(True) if source == "free" else None):
            return ThemeDialogOut(reply=reply_theme(history))
    except ValueError as exc:
        code = str(exc)
        detail = "Напишите, о чём история." if code == "short_draft" else "Текст не прошёл проверку."
        if code not in ("short_draft", "theme_rejected"):
            detail = "Не получилось разобрать историю."
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Модель сейчас не ответила. Попробуйте ещё раз.",
        ) from exc
