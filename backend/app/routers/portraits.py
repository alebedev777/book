import uuid
from asyncio import to_thread
from typing import Literal

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import init_auth_form
from app.characters.service import owned_character
from app.db import get_db
from app.generation.llm.model_profile import models_for, use_models
from app.generation.llm.moderation import moderate_text
from app.characters.portraits import entitlement, prepare, subject
from app.commerce.store import require_style
from app.worker.tasks import portrait_task

router = APIRouter(prefix="/api/characters", tags=["portraits"])


@router.post("/{character_id}/portraits")
async def portraits(
    character_id: uuid.UUID,
    action: Literal["read", "generate", "edit", "choose"] = Form(...),
    style: str = Form(...),
    target: str = Form("hero"),
    index: int = Form(-1),
    note: str = Form("", max_length=300),
    version: str = Form(""),
    auth: dict = Depends(init_auth_form),
    db: AsyncSession = Depends(get_db),
):
    require_style(style)
    child = await owned_character(db, character_id, auth["telegram_user_id"])
    grant = await db.run_sync(entitlement, child)
    subject(child, target)
    key = f"{target}:{style}"
    models = models_for(False)
    note = note.strip() if action == "edit" else ""
    if note:
        # Release the character while the external moderation service is working.
        await db.commit()
        with use_models(models):
            try:
                await to_thread(moderate_text, note)
            except ValueError:
                raise HTTPException(422, "Опишите только изменения внешности.")
        child = await owned_character(db, character_id, auth["telegram_user_id"])
        grant = await db.run_sync(entitlement, child)
        subject(child, target)
    result, job = prepare(child, key, grant, action, index, note, version)
    await db.commit()
    if job:
        try:
            portrait_task.apply_async(args=[str(child.id), key, job, index, note, models], retry=False)
        except Exception:
            child = await owned_character(db, character_id, auth["telegram_user_id"])
            current = (child.portraits or {}).get(key)
            if current and current.get("job") == job:
                child.portraits = {**child.portraits, key: {**current, "job": None, "failed": True}}
                await db.commit()
            raise HTTPException(503, "Не удалось начать. Попробуйте ещё раз.")
    return result
