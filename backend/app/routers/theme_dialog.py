from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.config import get_settings
from app.telegram_auth import validate_init_data
from app.theme_dialog import clip_history, reply_theme

router = APIRouter(prefix="/api", tags=["theme"])


class ThemeMessage(BaseModel):
    role: str
    content: str = ""


class ThemeDialogIn(BaseModel):
    init_data: str
    messages: list[ThemeMessage] = Field(default_factory=list)


class ThemeDialogOut(BaseModel):
    reply: str


@router.post("/theme-dialog", response_model=ThemeDialogOut)
async def post_theme_dialog(body: ThemeDialogIn) -> ThemeDialogOut:
    settings = get_settings()
    validate_init_data(body.init_data, settings.bot_token)
    history = clip_history(
        [
            (item.role, item.content.strip())
            for item in body.messages
            if item.role in ("user", "assistant") and item.content.strip()
        ]
    )
    try:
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
