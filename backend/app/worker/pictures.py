from sqlalchemy.orm import Session

from app.characters.context import allowed_people
from app.config import get_settings
from app.generation.media.image_generator import (
    generate_cast_reference,
    generate_cover_image,
    generate_hero_reference,
    generate_page_image,
    select_references,
)
from app.models import Character, Order
from app.orders.service import ensure_consent
from app.schemas import StoryBook
from app.storage import download_bytes, upload_bytes
from app.worker.demo_book import demo_image

settings = get_settings()


def load_order_photo(session: Session, order: Order) -> bytes:
    if order.photo_key:
        return download_bytes(order.photo_key)
    if order.character_id:
        character = session.get(Character, order.character_id)
        if character and character.photo_key:
            return download_bytes(character.photo_key)
    raise RuntimeError("photo_required")


def render_book(
    session: Session,
    order: Order,
    book: StoryBook,
    *,
    style_prompt: str,
    character_bible: str,
    photo: bytes | None,
    reused: tuple[str, str] | None,
    hero_sheet: bytes | None,
    panoramas: dict[int, bytes] | None = None,
) -> tuple[list[bytes], bytes | None, bytes | None]:
    page_images: list[bytes] = []
    cover_bytes: bytes | None = None
    prefix = f"orders/{order.id}"
    sheets: dict[str, bytes] = {}
    people = {person["id"]: person for person in allowed_people(order.child_context)}

    if settings.openai_api_key:
        on_stage = [member for member in book.cast if member.on_stage]
        for index, member in enumerate(on_stage):
            ensure_consent(session, order)
            if member.id == "hero" and reused:
                sheet = download_bytes(reused[1])
                hero_sheet = sheet
            elif member.id == "hero":
                if photo is None:
                    photo = load_order_photo(session, order)
                sheet = generate_hero_reference(
                    style_prompt=style_prompt,
                    character_bible=character_bible,
                    photo_reference=photo,
                    child_age=order.child_age,
                )
                upload_bytes(sheet, f"{prefix}/hero_reference.jpg", "image/jpeg")
                hero_sheet = sheet
            else:
                person = people.get(member.source_person_id or "", {})
                reference = download_bytes(person["photo_key"]) if person.get("photo_key") else None
                sheet = reference if person.get("approved") else generate_cast_reference(
                    member,
                    photo_reference=reference,
                    style_prompt=style_prompt,
                    child_age=order.child_age,
                )
                upload_bytes(sheet, f"{prefix}/cast/{member.id}.jpg", "image/jpeg")
            sheets[member.id] = sheet
            order.progress_percent = 35 + int(7 * (index + 1) / max(len(on_stage), 1))
            session.commit()

        ensure_consent(session, order)
        likeness, refs = select_references(book.cast, book.cover_in_frame, sheets)
        cover_bytes = generate_cover_image(
            style_prompt=style_prompt,
            references=refs,
            child_age=order.child_age,
            scene=book.cover_scene,
            camera=book.cover_camera,
            likeness=likeness,
            palette=book.palette,
            props=book.props,
        )
        upload_bytes(cover_bytes, f"{prefix}/cover.jpg", "image/jpeg")
        order.cover_key = f"{prefix}/cover.jpg"
        order.progress_percent = 48
        session.commit()

    for index, page in enumerate(book.pages):
        if settings.openai_api_key:
            ensure_consent(session, order)
            likeness, refs = select_references(book.cast, page.in_frame, sheets)
            scene = dict(
                style_prompt=style_prompt,
                illustration_scene=page.illustration_scene,
                references=refs,
                child_age=order.child_age,
                camera=page.camera,
                likeness=likeness,
                palette=book.palette,
                light=page.light,
                prop_state=page.prop_state,
                props=page.props,
                setting=page.setting,
            )
            img = generate_page_image(**scene)
        else:
            img = demo_image(page.page)
        if panoramas is not None and page.page in (4, 8):
            if settings.openai_api_key:
                scene["camera"] = ("Reveal the scale of the challenge." if page.page == 4 else
                                   "Reveal the consequences of the hero's choice.")
                wide = generate_page_image(**scene, panorama=True)
            else:
                wide = demo_image(-page.page)
            upload_bytes(wide, f"{prefix}/spreads/{page.page}.jpg", "image/jpeg")
            panoramas[page.page] = wide
        upload_bytes(img, f"{prefix}/pages/{page.page:02d}.jpg", "image/jpeg")
        page_images.append(img)
        order.progress_percent = 48 + int(38 * (index + 1) / len(book.pages))
        session.commit()

    if not settings.openai_api_key:
        cover_bytes = page_images[0] if page_images else demo_image(0)
        hero_sheet = hero_sheet or cover_bytes
        upload_bytes(cover_bytes, f"{prefix}/cover.jpg", "image/jpeg")
        order.cover_key = f"{prefix}/cover.jpg"

    return page_images, cover_bytes, hero_sheet
