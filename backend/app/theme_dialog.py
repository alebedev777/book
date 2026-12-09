from app.config import get_settings
from app.llm_json import complete_json
from app.moderation import moderate_text

_FALLBACKS = (
    "Кто в этой истории рядом с ребёнком?",
    "Что должно остаться правдой, без другого конца?",
    "Можно оставить в конце одну вещь из этого дня в руках у ребёнка.",
)


def _transcript(messages: list[tuple[str, str]]) -> str:
    lines: list[str] = []
    for role, text in messages[-12:]:
        who = "Родитель" if role == "user" else "Помощник"
        lines.append(f"{who}: {text.strip()}")
    return "\n".join(lines)[-4000:]


def reply_theme(messages: list[tuple[str, str]]) -> str:
    users = [text.strip() for role, text in messages if role == "user" and text.strip()]
    if not users or len(users[-1]) < 2:
        raise ValueError("short_draft")
    settings = get_settings()
    if settings.moderate_custom_themes:
        moderate_text(users[-1][:2000])
    if not settings.openai_api_key:
        return _FALLBACKS[min(len(users) - 1, len(_FALLBACKS) - 1)]
    data = complete_json("theme_chat", temperature=0.5, transcript=_transcript(messages))
    reply = str(data.get("reply") or "").strip()
    if len(reply) < 2:
        return _FALLBACKS[min(len(users) - 1, len(_FALLBACKS) - 1)]
    return reply[:400]
