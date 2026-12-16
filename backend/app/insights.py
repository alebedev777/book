import json
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog import get_class
from app.config import get_settings
from app.models import ClientInsight, ClientProfile, Order, OrderStatus
from app.openai_client import get_openai_client
from app.llm_json import model_for_prompt
from app.schemas import StoryBook

logger = logging.getLogger(__name__)


def theme_label(theme_id: str | None, door_id: str | None = None, custom_theme: str | None = None) -> str:
    custom = (custom_theme or "").strip()
    if custom:
        return custom[:80]
    if theme_id:
        found = get_class(theme_id)
        if found:
            door, item = found
            return f"{door.title_ru}: {item.title_ru}"
    if door_id == "own":
        return "Своя тема"
    return theme_id or door_id or "книга"


def _fallback_analysis(order: Order, book: StoryBook) -> str:
    parts: list[str] = []
    problem = (order.story_problem or "").strip()
    if problem:
        parts.append(problem)
    if book.adult_note.strip():
        parts.append(book.adult_note.strip())
    if book.title.strip():
        parts.append(f"Книга «{book.title.strip()}».")
    return " ".join(parts)[:2000]


def summarize_story(order: Order, book: StoryBook) -> str:
    fallback = _fallback_analysis(order, book)
    settings = get_settings()
    if not settings.openai_api_key:
        return fallback
    pages = "\n".join(page.text for page in book.pages)[:4000]
    try:
        client = get_openai_client()
        response = client.chat.completions.create(
            model=model_for_prompt("insights", settings),
            temperature=0.2,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Отметь, какие трудности ребёнка поднимает эта детская книга. "
                        "Два-три предложения по-русски, без советов что купить."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Тема: {theme_label(order.theme_id, order.door_id, order.custom_theme)}\n"
                        f"Слова родителя: {order.story_problem or 'не указаны'}\n"
                        f"Заметка книги: {book.adult_note or 'нет'}\n"
                        f"Текст:\n{pages}"
                    ),
                },
            ],
        )
        text = (response.choices[0].message.content or "").strip()
        return (text or fallback)[:2000]
    except Exception:
        logger.exception("story summary failed order=%s", order.id)
        return fallback


def record_insight(session: Session, order: Order, book: StoryBook) -> None:
    existing = session.scalar(select(ClientInsight.id).where(ClientInsight.order_id == order.id))
    if existing is not None:
        refresh_profile(session, order.telegram_user_id)
        return
    session.add(
        ClientInsight(
            telegram_user_id=order.telegram_user_id,
            order_id=order.id,
            door_id=order.door_id,
            theme_id=order.theme_id,
            problem_text=(order.story_problem or "").strip()[:2000] or None,
            analysis=summarize_story(order, book),
        )
    )
    session.flush()
    refresh_profile(session, order.telegram_user_id)


def refresh_profile(session: Session, telegram_user_id: int) -> ClientProfile:
    profile = session.get(ClientProfile, telegram_user_id)
    if profile is None:
        profile = ClientProfile(telegram_user_id=telegram_user_id, summary="", themes=[])
        session.add(profile)

    insights = list(
        session.scalars(
            select(ClientInsight)
            .where(ClientInsight.telegram_user_id == telegram_user_id)
            .order_by(ClientInsight.created_at)
        ).all()
    )
    orders = list(
        session.scalars(
            select(Order)
            .where(Order.telegram_user_id == telegram_user_id, Order.status == OrderStatus.done)
            .order_by(Order.created_at)
        ).all()
    )
    counts: dict[str, int] = {}
    lines: list[str] = []
    seen_orders = {item.order_id for item in insights}
    for item in insights:
        label = theme_label(item.theme_id, item.door_id)
        counts[label] = counts.get(label, 0) + 1
        detail = (item.analysis or item.problem_text or "").strip()
        lines.append(f"- {label}" + (f": {detail[:400]}" if detail else ""))
    for order in orders:
        if order.id in seen_orders:
            continue
        label = theme_label(order.theme_id, order.door_id, order.custom_theme)
        counts[label] = counts.get(label, 0) + 1
        problem = (order.story_problem or "").strip()
        lines.append(f"- {label}" + (f": {problem[:400]}" if problem else ""))

    profile.summary = "\n".join(lines)[:4000]
    profile.themes = [{"title": title, "count": count} for title, count in counts.items()]
    return profile


def parse_suggestion(raw: str) -> tuple[str, str] | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    if not isinstance(data, dict):
        return None
    topic = str(data.get("topic") or "").strip()
    why = str(data.get("why") or "").strip()
    if not topic:
        return None
    return topic[:200], why[:500]


def propose_topic(profile: ClientProfile, child_name: str) -> tuple[str, str]:
    fallback_topic = "Белочка придумала игру для двоих, а в гости пришли сразу трое друзей."
    fallback_why = "Как изменить игру, чтобы все могли участвовать?"
    if fallback_topic in (profile.last_suggestion_text or ""):
        fallback_topic = "У медвежонка рухнула башня. Он хотел всё убрать, а потом заметил, что кубики легли в длинную извилистую линию."
        fallback_why = "Что бы ты построил из этих кубиков теперь?"

    settings = get_settings()
    if not settings.openai_api_key or not (profile.summary or "").strip():
        return fallback_topic, fallback_why
    try:
        client = get_openai_client()
        response = client.chat.completions.create(
            model=model_for_prompt("insights", settings),
            temperature=0.5,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты предлагаешь родителю одну тему следующей детской книги. "
                        "Ответь JSON-объектом с полями topic и why. "
                        "topic — завязка истории в одном-двух коротких предложениях по-русски. Покажи героя и его выбор. "
                        "why — один простой открытый вопрос ребёнку о поступке героя. Без морали и подсказки ответа. "
                        "Не повторяй прошлую формулировку. Не предлагай купить подписку."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Ребёнок: {child_name or 'не назван'}\n"
                        f"Прошлая формулировка: {profile.last_suggestion_text or 'ещё не было'}\n"
                        f"Что уже читали:\n{profile.summary}"
                    ),
                },
            ],
        )
        parsed = parse_suggestion(response.choices[0].message.content or "")
        if parsed and parsed[1].endswith("?"):
            return parsed
    except Exception:
        logger.exception("topic proposal failed user=%s", profile.telegram_user_id)
    return fallback_topic, fallback_why
