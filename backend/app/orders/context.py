from copy import deepcopy

from sqlalchemy import select

from app.catalog import get_class
from app.characters.context import allowed_people
from app.models import Character
from app.storage import download_bytes, upload_bytes


def freeze_context(order, character, copied):
    """Snapshot only permitted references. Later edits cannot change a queued book."""
    snapshot = deepcopy(character.context or {})
    avoid = snapshot.get("profile", {}).get("avoid", [])
    selected = get_class(order.theme_id) if order.theme_id else None
    if selected and set(selected[1].conflicts).intersection(avoid):
        raise ValueError("excluded_theme")
    snapshot["people"] = allowed_people(snapshot)

    def copy_ref(target, raw, key):
        portrait = (getattr(character, "portraits", None) or {}).get(f"{target}:{order.style_id}", {})
        approved = None if order.is_gift else portrait.get("selected")
        source = approved or raw
        upload_bytes(download_bytes(source), key, "image/jpeg")
        copied.append(key)
        return bool(approved)

    if order.source:
        snapshot["origin"] = character.photo_key
        snapshot["approved"] = copy_ref("hero", character.photo_key, order.photo_key)
    for person in snapshot["people"]:
        if person.get("photo_key"):
            key = f"orders/{order.id}/people/{person['id']}.jpg"
            person["origin"] = person["photo_key"]
            person["approved"] = copy_ref(person["id"], person["photo_key"], key)
            person["photo_key"] = key
    order.child_context = snapshot


def ensure_consent(session, order, *, final=False):
    """Stop unpublished work after someone leaves the cast or withdraws a photo."""
    context = order.child_context or {}
    if not context.get("origin"):
        return
    query = select(Character.photo_key, Character.context).where(
        Character.id == order.character_id, Character.telegram_user_id == order.telegram_user_id
    )
    row = session.execute(query.with_for_update() if final else query).first()
    if not row or row.photo_key != context["origin"]:
        raise ValueError("photo_changed")
    current = {p["id"]: p for p in allowed_people(row.context)}
    for person in context.get("people", []):
        live = current.get(person["id"])
        if not live or (person.get("origin") and person["origin"] != live.get("photo_key")):
            raise ValueError("person_changed")
