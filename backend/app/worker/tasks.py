import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.billing import refund_reserved_book
from app.bot_notify import send_book_to_user_sync, send_text_sync
from app.art_director import collect_cast, direct_book
from app.catalog import get_style_illustration_brief, get_theme_learning_goal, load_styles
from app.config import get_settings
from app.db import SyncSession
from app.image_generator import (
    describe_child_from_photo,
    generate_cast_reference,
    generate_cover_image,
    generate_hero_reference,
    generate_page_image,
    select_references,
)
from app.models import Character, CharacterLook, DeliveryStatus, LookStatus, Order, OrderStatus
from app.pdf_builder import build_pdf
from app.schemas import StoryBook
from app.storage import delete_object, download_bytes, upload_bytes
from app.story_generator import generate_story
from app.observability import flush_langfuse, observe, order_trace
from app.worker.celery_app import celery_app

settings = get_settings()
logger = logging.getLogger(__name__)
MAX_DELIVERY_ATTEMPTS = 8


def _resolve_learning_goal(order: Order) -> str:
    if order.theme_id:
        goal = get_theme_learning_goal(order.theme_id)
        if goal:
            return goal
    if order.custom_theme:
        return order.custom_theme
    return "Доброта и забота о других."


def _set_progress(session: Session, order: Order, status: OrderStatus, percent: int) -> None:
    order.status = status
    order.progress_percent = percent
    session.commit()


def _reusable_hero(session: Session, order: Order) -> tuple[str, str] | None:
    if order.character_id is None:
        return None
    character = session.get(Character, order.character_id)
    if character is None or not character.character_bible:
        return None
    look = session.scalar(
        select(CharacterLook).where(
            CharacterLook.character_id == character.id,
            CharacterLook.style_id == order.style_id,
            CharacterLook.status == LookStatus.ready,
        )
    )
    if look is None or not look.image_key:
        return None
    return character.character_bible, look.image_key


def _load_order_photo(session: Session, order: Order) -> bytes:
    if order.photo_key:
        return download_bytes(order.photo_key)
    if order.character_id:
        character = session.get(Character, order.character_id)
        if character and character.photo_key:
            return download_bytes(character.photo_key)
    raise RuntimeError("photo_required")


def _resolve_character_bible(
    session: Session,
    order: Order,
    *,
    photo: bytes | None,
) -> tuple[str, bytes, tuple[str, str] | None]:
    """Как generate_book_local: после текста — bible по фото; reuse look / сохранённый bible."""
    reused = _reusable_hero(session, order)
    if reused:
        if photo is None:
            photo = _load_order_photo(session, order)
        return reused[0], photo, reused

    character = session.get(Character, order.character_id) if order.character_id else None
    if character and character.character_bible:
        if photo is None:
            photo = _load_order_photo(session, order)
        return character.character_bible.strip(), photo, None

    if photo is None:
        photo = _load_order_photo(session, order)
    bible = describe_child_from_photo(photo, child_age=order.child_age)
    if character and not character.character_bible:
        character.character_bible = bible
    order.character_bible = bible
    session.flush()
    return bible, photo, None


@observe(name="generate_book")
def _generate_book_pipeline(self, order: Order, session: Session) -> None:
    page_count = settings.mvp_pages
    learning_goal = _resolve_learning_goal(order)
    style_prompt = get_style_illustration_brief(order.style_id) or ""
    order_id = order.id
    user_id = order.telegram_user_id

    try:
        _set_progress(session, order, OrderStatus.generating_text, 10)

        photo: bytes | None = None
        hero_sheet: bytes | None = None
        reused: tuple[str, str] | None = None
        if not settings.openai_api_key:
            book = _demo_story(order.child_name, page_count)
            reused = _reusable_hero(session, order)
            character_bible = reused[0] if reused else "A cheerful child with short brown hair, rosy cheeks, yellow sweater."
        else:
            # 1/8 текст (generate_book_local)
            generated = generate_story(
                child_name=order.child_name,
                child_age=order.child_age,
                learning_goal=learning_goal,
                theme_id=order.theme_id,
                page_count=page_count,
                problem=order.story_problem or "",
                register=order.story_register or "life",
                who=order.story_who or "",
                scene=order.story_scene or "",
            )
            book = generated.book
            # 2/8 описание героя по фото
            character_bible, photo, reused = _resolve_character_bible(session, order, photo=photo)
            # 3/8–4/8 cast + art direction
            collect_cast(
                book,
                character_bible=character_bible,
                child_age=order.child_age,
                situation=generated.situation,
            )
            direct_book(
                book,
                character_bible=character_bible,
                style_prompt=style_prompt,
                child_age=order.child_age,
                situation=generated.situation,
            )

        order.story_json = book.model_dump()
        order.character_bible = character_bible
        session.commit()

        _set_progress(session, order, OrderStatus.generating_images, 35)
        page_images: list[bytes] = []
        cover_bytes: bytes | None = None
        prefix = f"orders/{order.id}"

        sheets: dict[str, bytes] = {}
        if settings.openai_api_key:
            on_stage = [member for member in book.cast if member.on_stage]
            for index, member in enumerate(on_stage):
                if member.id == "hero" and reused:
                    sheet = download_bytes(reused[1])
                    hero_sheet = sheet
                elif member.id == "hero":
                    if photo is None:
                        photo = _load_order_photo(session, order)
                    sheet = generate_hero_reference(
                        style_prompt=style_prompt,
                        character_bible=character_bible,
                        photo_reference=photo,
                        child_age=order.child_age,
                    )
                    upload_bytes(sheet, f"{prefix}/hero_reference.jpg", "image/jpeg")
                    hero_sheet = sheet
                else:
                    sheet = generate_cast_reference(
                        member,
                        style_prompt=style_prompt,
                        child_age=order.child_age,
                    )
                    upload_bytes(sheet, f"{prefix}/cast/{member.id}.jpg", "image/jpeg")
                sheets[member.id] = sheet
                order.progress_percent = 35 + int(7 * (index + 1) / max(len(on_stage), 1))
                session.commit()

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
            order.progress_percent = 48
            session.commit()

        for i, page in enumerate(book.pages):
            if settings.openai_api_key:
                likeness, refs = select_references(book.cast, page.in_frame, sheets)
                img = generate_page_image(
                    style_prompt=style_prompt,
                    illustration_scene=page.illustration_scene,
                    references=refs,
                    child_age=order.child_age,
                    camera=page.camera,
                    likeness=likeness,
                    palette=book.palette,
                    light=page.light,
                    prop_state=page.prop_state,
                    props=book.props,
                )
            else:
                img = _demo_image(page.page)
            key = f"{prefix}/pages/{page.page:02d}.jpg"
            upload_bytes(img, key, "image/jpeg")
            page_images.append(img)
            pct = 48 + int(38 * (i + 1) / len(book.pages))
            order.progress_percent = pct
            session.commit()

        if not settings.openai_api_key:
            cover_bytes = page_images[0] if page_images else _demo_image(0)
            hero_sheet = hero_sheet or cover_bytes

        _set_progress(session, order, OrderStatus.building_pdf, 88)
        pdf_bytes = build_pdf(book=book, page_images=page_images, cover_image=cover_bytes)
        pdf_key = f"{prefix}/book.pdf"
        upload_bytes(pdf_bytes, pdf_key, "application/pdf")

        preview_keys = [f"{prefix}/pages/{book.pages[i].page:02d}.jpg" for i in range(min(4, len(book.pages)))]
        order.pdf_key = pdf_key
        order.preview_keys = preview_keys
        order.page_count = len(book.pages)
        order.status = OrderStatus.done
        order.delivery_status = DeliveryStatus.pending
        order.progress_percent = 100
        order.error_code = None
        order.error_message = None
        session.commit()

        if order.character_id:
            try:
                _save_character_portrait(session, order, character_bible, hero_sheet)
                generate_character_looks_task.delay(str(order.character_id))
            except Exception:
                logger.exception("character portrait failed order=%s", order.id)
                session.rollback()

        try:
            from app.insights import record_insight

            record_insight(session, order, book)
            session.commit()
        except Exception:
            logger.exception("client insight failed order=%s", order.id)
            session.rollback()

        celery_app.send_task("app.worker.tasks.send_book_task", args=[str(order.id)])
    except Exception as exc:
        session.rollback()
        failed = session.get(Order, order_id)
        if failed is None:
            raise
        if failed.status == OrderStatus.done:
            celery_app.send_task("app.worker.tasks.send_book_task", args=[str(failed.id)])
            return
        if self.request.retries >= self.max_retries:
            failed.status = OrderStatus.failed
            failed.error_code = "generation_failed"
            failed.error_message = "Не удалось создать книгу. Попробуйте позже."
            failed.progress_percent = 0
            refund_reserved_book(session, user_id, order_id)
            session.commit()
            try:
                send_text_sync(
                    telegram_user_id=user_id,
                    text="Не удалось создать книгу. Книга вернулась на баланс, можно попробовать ещё раз.",
                )
            except Exception:
                logger.exception("failure notice failed order=%s", order_id)
            raise RuntimeError("generation_failed") from exc
        raise self.retry(exc=exc, countdown=30) from exc


@celery_app.task(name="app.worker.tasks.send_book_task")
def send_book_task(order_id: str) -> None:
    try:
        oid = uuid.UUID(order_id)
    except ValueError:
        return
    with SyncSession() as session:
        claimed = session.execute(
            update(Order)
            .where(
                Order.id == oid,
                Order.status == OrderStatus.done,
                Order.delivery_status != DeliveryStatus.sent,
                Order.delivery_attempts < MAX_DELIVERY_ATTEMPTS,
            )
            .values(
                delivery_status=DeliveryStatus.sending,
                delivery_attempts=Order.delivery_attempts + 1,
            )
        )
        if claimed.rowcount != 1:
            session.rollback()
            return
        session.commit()
        order = session.get(Order, oid)
        if order is None or not order.pdf_key:
            return
        title = "Книга"
        adult_note = ""
        if isinstance(order.story_json, dict):
            if order.story_json.get("title"):
                title = str(order.story_json["title"])
            if order.story_json.get("adult_note"):
                adult_note = str(order.story_json["adult_note"])
        pdf_key = order.pdf_key
        preview_keys = list(order.preview_keys or [])
        user_id = order.telegram_user_id
    try:
        pdf_bytes = download_bytes(pdf_key)
        previews: list[bytes] = []
        for key in preview_keys[:4]:
            try:
                previews.append(download_bytes(key))
            except Exception:
                logger.exception("preview download failed key=%s", key)
        send_book_to_user_sync(
            telegram_user_id=user_id,
            pdf_bytes=pdf_bytes,
            title=title,
            adult_note=adult_note,
            preview_images=previews,
        )
    except Exception:
        logger.exception("book delivery failed order=%s", order_id)
        with SyncSession() as session:
            order = session.get(Order, oid)
            if order is not None and order.delivery_status != DeliveryStatus.sent:
                order.delivery_status = DeliveryStatus.failed
                session.commit()
        return
    with SyncSession() as session:
        order = session.get(Order, oid)
        if order is not None:
            order.delivery_status = DeliveryStatus.sent
            session.commit()


@celery_app.task(name="app.worker.tasks.retry_undelivered_books")
def retry_undelivered_books() -> int:
    from app.suggestions import retry_undelivered_books as enqueue_undelivered

    return enqueue_undelivered()


@celery_app.task(name="app.worker.tasks.suggest_daily_topics")
def suggest_daily_topics() -> int:
    from app.suggestions import run_daily_suggestions

    return run_daily_suggestions()


@celery_app.task(name="app.worker.tasks.generate_book_task", bind=True, max_retries=2)
def generate_book_task(self, order_id: str) -> None:
    try:
        oid = uuid.UUID(order_id)
        with SyncSession() as session:
            order = session.get(Order, oid)
            if not order:
                return
            if order.status == OrderStatus.done:
                return
            with order_trace(
                order_id,
                telegram_user_id=order.telegram_user_id,
                theme_id=order.theme_id,
                style_id=order.style_id,
                child_name=order.child_name,
            ):
                _generate_book_pipeline(self, order, session)
    finally:
        flush_langfuse()


def _look_row(session: Session, character_id: uuid.UUID, style_id: str) -> CharacterLook | None:
    return session.scalar(
        select(CharacterLook).where(
            CharacterLook.character_id == character_id,
            CharacterLook.style_id == style_id,
        )
    )


def _save_character_portrait(
    session: Session,
    order: Order,
    character_bible: str,
    hero_sheet: bytes | None,
) -> None:
    if order.character_id is None:
        return
    character = session.get(Character, order.character_id)
    if character is None:
        return
    if character_bible and not character.character_bible:
        character.character_bible = character_bible
    if hero_sheet:
        key = f"characters/{character.id}/looks/{order.style_id}.jpg"
        upload_bytes(hero_sheet, key, "image/jpeg")
        look = _look_row(session, character.id, order.style_id)
        if look is None:
            look = CharacterLook(
                id=uuid.uuid4(),
                character_id=character.id,
                style_id=order.style_id,
                image_key=key,
                status=LookStatus.ready,
            )
            session.add(look)
        else:
            look.image_key = key
            look.status = LookStatus.ready
    for style in load_styles():
        if style.id == order.style_id and hero_sheet:
            continue
        existing = _look_row(session, character.id, style.id)
        if existing is None:
            session.add(
                CharacterLook(
                    id=uuid.uuid4(),
                    character_id=character.id,
                    style_id=style.id,
                    status=LookStatus.pending,
                )
            )
    session.commit()


@celery_app.task(name="app.worker.tasks.generate_character_looks_task")
def generate_character_looks_task(character_id: str) -> None:
    try:
        cid = uuid.UUID(character_id)
        with SyncSession() as session:
            character = session.get(Character, cid)
            if character is None or not character.character_bible or not character.photo_key:
                return
            photo: bytes | None = None
            for style in load_styles():
                look = _look_row(session, character.id, style.id)
                if look is not None and look.status == LookStatus.ready and look.image_key:
                    continue
                if look is None:
                    look = CharacterLook(
                        id=uuid.uuid4(),
                        character_id=character.id,
                        style_id=style.id,
                        status=LookStatus.pending,
                    )
                    session.add(look)
                else:
                    look.status = LookStatus.pending
                session.commit()
                try:
                    if settings.openai_api_key:
                        if photo is None:
                            photo = download_bytes(character.photo_key)
                        sheet = generate_hero_reference(
                            style_prompt=get_style_illustration_brief(style.id) or "",
                            character_bible=character.character_bible,
                            photo_reference=photo,
                            child_age=character.age,
                        )
                    else:
                        sheet = _demo_image(0)
                    key = f"characters/{character.id}/looks/{style.id}.jpg"
                    upload_bytes(sheet, key, "image/jpeg")
                    look.image_key = key
                    look.status = LookStatus.ready
                except Exception:
                    look.status = LookStatus.failed
                session.commit()
    finally:
        flush_langfuse()


@celery_app.task(name="app.worker.tasks.cleanup_expired_photos")
def cleanup_expired_photos() -> int:
    now = datetime.now(UTC)
    removed = 0
    with SyncSession() as session:
        rows = session.execute(
            select(Order).where(Order.expires_at.is_not(None), Order.expires_at < now, Order.photo_key.is_not(None))
        ).scalars()
        for order in rows:
            try:
                delete_object(order.photo_key)
                order.photo_key = None
                removed += 1
            except Exception:
                continue
        session.commit()
    return removed


def _demo_story(child_name: str, page_count: int) -> StoryBook:
    from app.schemas import StoryPage

    hero = child_name[:1].upper() + "ушка" if child_name else "Герой"
    pages = [
        StoryPage(
            page=i + 1,
            text=f"Жил-был {hero}. В этот день он учился важному уроку — шаг за шагом, стр. {i + 1}.",
            illustration_scene=f"A child exploring a sunny meadow, page {i + 1}, whimsical storybook scene",
        )
        for i in range(page_count)
    ]
    return StoryBook(title="Камешек у двери", hero_name=hero, pages=pages)


def _demo_image(page: int) -> bytes:
    from PIL import Image, ImageDraw
    import io

    img = Image.new("RGB", (512, 512), color=(240, 248, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((156, 120, 356, 320), fill=(255, 220, 180))
    draw.text((200, 400), f"Page {page}", fill=(50, 50, 80))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()