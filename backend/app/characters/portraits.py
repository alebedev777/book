"""Versioned, consent-scoped portrait choices. No model calls inside row locks."""

import logging
import uuid
from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.catalog import get_style_illustration_brief
from app.characters.context import allowed_people
from app.db import SyncSession
from app.errors import AppError
from app.generation.media.image_transport import request_image
from app.generation.llm.model_profile import use_models
from app.models import Character
from app.storage import delete_object, download_bytes, public_url, upload_bytes
from app.commerce.store import active

logger = logging.getLogger(__name__)


def entitlement(db, child):
    uid = child.telegram_user_id
    for period in active(db, uid):
        if period.character_id == child.id:
            return str(period.id)
    raise AppError(403, "Выбор образа доступен по подписке на этого героя.")


def subject(child, target):
    if target == "hero":
        return child.photo_key, f"a child aged {child.age or 5}"
    for person in allowed_people(child.context):
        if person["id"] == target and person.get("photo_key"):
            return person["photo_key"], person["role"]
    raise AppError(409, "Разрешите участие близкого и добавьте фото.")


def clear_portraits(child, target=None):
    keep, remove = {}, []
    for key, row in (getattr(child, "portraits", None) or {}).items():
        if target is None or key.startswith(f"{target}:"):
            remove.extend(row.get("images", []))
        else:
            keep[key] = row
    child.portraits = keep
    return remove


def view(row, remaining):
    images = row.get("images", [])
    return dict(
        images=[public_url(k) for k in images],
        selected=images.index(row["selected"]) if row.get("selected") in images else None,
        remaining=remaining,
        pending=bool(row.get("job")),
        failed=row.get("failed", False),
        version=row.get("version", ""),
    )


def prepare(child, key, grant, action, index, note, version):
    data = deepcopy(child.portraits or {})
    row = data.setdefault(key, {"images": []})
    for item in data.values():
        if item.get("job") and datetime.fromisoformat(item["since"]) < datetime.now(UTC) - timedelta(
            minutes=15
        ):
            item.update(job=None, failed=True)
            child.portraits = data
    target = key.split(":", 1)[0]
    used = sum(
        r.get("edits", 0) + int(bool(r.get("job") and r.get("images")))
        for k, r in data.items()
        if k.startswith(f"{target}:") and r.get("grant") == grant
    )
    remaining = max(0, 2 - used)
    if action == "read":
        return view(row, remaining), None
    if row.get("job") or row.get("version", "") != version:
        raise AppError(409, "Образы обновились. Откройте их ещё раз.")
    if action in ("choose", "edit") and not 0 <= index < len(row["images"]):
        raise AppError(422, "Выберите вариант.")
    if row.get("grant") != grant:
        row.update(grant=grant, edits=0)
    if action == "choose":
        row.update(selected=row["images"][index], version=str(uuid.uuid4()))
    else:
        if action == "generate" and row["images"]:
            raise AppError(409, "Варианты уже готовы.")
        if action == "edit" and (not note.strip() or not remaining):
            raise AppError(409, "Укажите правку и проверьте остаток попыток.")
        row.update(job=str(uuid.uuid4()), since=datetime.now(UTC).isoformat(), failed=False)
    child.portraits = data
    return view(row, remaining), row.get("job")


def render_choices(child_id, key, job, index, note, models):
    target, style = key.split(":", 1)
    with SyncSession() as db:
        child = db.get(Character, child_id)
        row = (child.portraits or {}).get(key) if child else None
        if not row or row.get("job") != job:
            return
        photo, role = subject(child, target)
        prior = row["images"][index] if note else None
    uploaded = []
    failed = False
    try:
        refs = [download_bytes(photo)]
        if prior:
            refs.append(download_bytes(prior))
        prompt = (
            f"{get_style_illustration_brief(style)}. One character, {role}, from photo 1. "
            "Children's picture book reference. Match age, skin, eyes, hair and face shape. "
            "Full body, natural proportions, front three-quarter view, simple clothes, "
            "neutral plain backdrop, soft smile. Wholesome, child-safe. No text or collage. "
        )
        variants = (
            [f"Correct reference 2. Only apply these appearance notes: {note}"]
            if prior
            else [
                "Emphasize faithful facial geometry.",
                "Preserve the exact hairstyle and hairline.",
                "Capture the subject's distinctive eyes and expression.",
            ]
        )
        with use_models(models):
            for variant in variants:
                # A photo can be replaced or withdrawn while a batch is running.
                with SyncSession() as check:
                    current = check.get(Character, child_id)
                    if not current or (current.portraits or {}).get(key, {}).get("job") != job:
                        break
                image = request_image(prompt + variant, references=refs, stage="portrait")
                path = f"characters/{child_id}/portraits/{uuid.uuid4()}.jpg"
                upload_bytes(image, path, "image/jpeg")
                uploaded.append(path)
    except Exception:
        logger.exception("Portrait generation failed job=%s", job)
        failed = True
    with SyncSession() as db:
        child = db.get(Character, child_id, with_for_update=True)
        data = deepcopy(child.portraits or {}) if child else {}
        row = data.get(key)
        if row and row.get("job") == job:
            row.update(job=None, failed=failed, version=str(uuid.uuid4()))
            if not failed:
                row["images"].extend(uploaded)
                row["edits"] += int(bool(prior))
            child.portraits = data
            db.commit()
            if not failed:
                return
    for key in uploaded:
        delete_object(key)
