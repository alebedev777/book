import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.generation.art.director import collect_cast, direct_book
from app.commerce.billing import refund_order_book
from app.telegram.notify import send_text_sync
from app.messaging.format import book_fail_text
from app.catalog import get_style_illustration_brief, get_theme_learning_goal
from app.config import get_settings
from app.generation.images.generator import describe_child_from_photo
from app.generation.llm.insights import record_insight
from app.models import Character, CharacterLook, DeliveryStatus, LookStatus, Order, OrderStatus, User
from app.orders.context import ensure_consent
from app.observability import observe
from app.generation.render.pdf_builder import build_pdf
from app.storage import upload_bytes
from app.commerce.store import next_free
from app.story import StoryQualityError, generate_story
from app.worker.celery_app import celery_app
from app.worker.demo_book import demo_story
from app.worker.pictures import load_order_photo, render_book
from app.worker.portraits import save_character_portrait
from app.reporting.events import record_order_event
from app.orders.classify import apply_order_classification

settings = get_settings()
logger = logging.getLogger(__name__)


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
    record_order_event(session, order, kind="status", status=status, meta={"progress": percent})
    session.commit()


def _page_count(order: Order) -> int:
    return settings.gift_pages if order.is_gift else settings.max_pages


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


def _resolve_character_bible(
    session: Session,
    order: Order,
    *,
    photo: bytes | None,
) -> tuple[str, bytes, tuple[str, str] | None]:
    """Внешность только для иллюстратора, включая ранее сохранённый образ."""
    if getattr(order, "source", None):
        photo = photo or load_order_photo(session, order)
        bible = describe_child_from_photo(photo, child_age=order.child_age)
        approved = (order.child_context or {}).get("approved")
        return bible, photo, (bible, order.photo_key) if approved else None
    reused = _reusable_hero(session, order)
    if reused:
        if photo is None:
            photo = load_order_photo(session, order)
        return reused[0], photo, reused

    character = session.get(Character, order.character_id) if order.character_id else None
    if character and character.character_bible:
        if photo is None:
            photo = load_order_photo(session, order)
        return character.character_bible.strip(), photo, None

    if photo is None:
        photo = load_order_photo(session, order)
    bible = describe_child_from_photo(photo, child_age=order.child_age)
    if character and not character.character_bible:
        character.character_bible = bible
    order.character_bible = bible
    session.flush()
    return bible, photo, None


def _write_story(session: Session, order: Order, page_count: int, learning_goal: str, style_prompt: str):
    photo: bytes | None = None
    reused: tuple[str, str] | None = None
    generated = None
    if not settings.openai_api_key:
        book = demo_story(order.child_name, page_count)
        reused = None if getattr(order, "source", None) else _reusable_hero(session, order)
        character_bible = reused[0] if reused else "A cheerful child with short brown hair, rosy cheeks, yellow sweater."
    else:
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
            child_context=order.child_context,
        )
        book = generated.book
        ensure_consent(session, order)
        character_bible, photo, reused = _resolve_character_bible(session, order, photo=photo)
        collect_cast(
            book,
            character_bible=character_bible,
            child_age=order.child_age,
            situation=generated.situation,
            child_context=order.child_context,
        )
        direct_book(
            book,
            character_bible=character_bible,
            style_prompt=style_prompt,
            child_age=order.child_age,
            situation=generated.situation,
            spine=generated.spine,
        )

    order.story_json = book.model_dump()
    if generated is not None:
        order.story_json = {
            **order.story_json,
            "generation": {
                "situation": generated.situation, "spine": generated.spine,
                "review": generated.review,
            },
        }
    order.character_bible = character_bible
    session.commit()
    return book, character_bible, photo, reused


def _render_pdf(session: Session, order: Order, book, character_bible: str, photo, reused, style_prompt: str):
    spreads = {} if getattr(order, "source", None) and not order.is_gift else None
    page_images, cover_bytes, hero_sheet = render_book(
        session, order, book, panoramas=spreads,
        style_prompt=style_prompt,
        character_bible=character_bible,
        photo=photo,
        reused=reused,
        hero_sheet=None,
    )
    prefix = f"orders/{order.id}"
    _set_progress(session, order, OrderStatus.building_pdf, 88)
    layout = dict(book=book, page_images=page_images, cover_image=cover_bytes, panoramas=spreads)
    pdf_bytes = build_pdf(**layout)
    if getattr(order, "source", None):
        order.print_key = f"{prefix}/print.pdf"
        upload_bytes(build_pdf(**layout, printing=True), order.print_key, "application/pdf")
    if spreads:
        order.story_json = {**order.story_json, "spreads": sorted(spreads)}
    pdf_key = f"{prefix}/book.pdf"
    upload_bytes(pdf_bytes, pdf_key, "application/pdf")
    preview_keys = [f"{prefix}/pages/{book.pages[i].page:02d}.jpg" for i in range(min(4, len(book.pages)))]
    return pdf_key, preview_keys, spreads, hero_sheet


def _finish_order(session: Session, order: Order, book, pdf_key: str, preview_keys, spreads, character_bible: str, hero_sheet):
    user_id = order.telegram_user_id
    if order.is_gift:
        user = session.get(User, user_id, with_for_update=True)
    ensure_consent(session, order, final=True)
    order.pdf_key = pdf_key
    order.preview_keys = preview_keys
    order.page_count = len(book.pages) + 2 * len(spreads or {})
    order.status = OrderStatus.done
    send = (order.child_context or {}).get("send_to_chat", True)
    order.delivery_status = DeliveryStatus.pending if send else DeliveryStatus.sent
    if order.is_gift:
        user.free_after = next_free(datetime.now(UTC))
        user.gift_available = False
    order.progress_percent = 100
    order.error_code = None
    order.error_message = None
    apply_order_classification(order)
    record_order_event(session, order, kind="status", status=OrderStatus.done)
    session.commit()

    if order.character_id and not getattr(order, "source", None):
        try:
            save_character_portrait(session, order, character_bible, hero_sheet)
        except Exception:
            logger.exception("character portrait failed order=%s", order.id)
            session.rollback()

    try:
        record_insight(session, order, book)
        session.commit()
    except Exception:
        logger.exception("client insight failed order=%s", order.id)
        session.rollback()

    if send and not getattr(order, "deliver_at", None):
        celery_app.send_task("app.worker.tasks.send_book_task", args=[str(order.id)])


def _fail_order(session: Session, order_id, user_id: int, exc: Exception) -> None:
    session.rollback()
    failed = session.get(Order, order_id)
    if failed is None:
        raise exc
    if failed.status == OrderStatus.done:
        celery_app.send_task("app.worker.tasks.send_book_task", args=[str(failed.id)])
        return
    failed.status = OrderStatus.failed
    failed.error_code = "story_quality_failed" if isinstance(exc, StoryQualityError) else "generation_failed"
    if isinstance(exc, StoryQualityError):
        failed.story_json = {**(failed.story_json or {}), "generation": {"review": exc.audit}}
    failed.error_message = "Не удалось создать книгу. Попробуйте позже."
    failed.progress_percent = 0
    record_order_event(
        session,
        failed,
        kind="error",
        status=OrderStatus.failed,
        error_code=failed.error_code,
    )
    refund_order_book(session, failed)
    session.commit()
    try:
        send_text_sync(
            telegram_user_id=user_id,
            text=book_fail_text(
                gift=bool(failed.is_gift),
                subscription=getattr(failed, "source", None) == "subscription",
            ),
        )
    except Exception:
        logger.exception("failure notice failed order=%s", order_id)
    raise RuntimeError("generation_failed") from exc


@observe(name="generate_book")
def run_book_pipeline(order: Order, session: Session) -> None:
    page_count = _page_count(order)
    learning_goal = _resolve_learning_goal(order)
    style_prompt = get_style_illustration_brief(order.style_id) or ""
    order_id = order.id
    user_id = order.telegram_user_id

    try:
        _set_progress(session, order, OrderStatus.generating_text, 10)
        ensure_consent(session, order)
        book, character_bible, photo, reused = _write_story(
            session, order, page_count, learning_goal, style_prompt
        )
        _set_progress(session, order, OrderStatus.generating_images, 35)
        pdf_key, preview_keys, spreads, hero_sheet = _render_pdf(
            session, order, book, character_bible, photo, reused, style_prompt
        )
        _finish_order(session, order, book, pdf_key, preview_keys, spreads, character_bible, hero_sheet)
    except Exception as exc:
        _fail_order(session, order_id, user_id, exc)
