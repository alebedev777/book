from app.config import get_settings
from app.llm_json import complete_json
from app.moderation import moderate_text

_FALLBACKS = (
    "Кто в этой истории рядом с ребёнком?",
    "Что должно остаться правдой, без другого конца?",
    "Можно оставить в конце одну вещь из этого дня в руках у ребёнка.",
)
_KEEP_TURNS = 12
_TURN_LIMIT = 2000


def _transcript(messages: list[tuple[str, str]]) -> str:
    lines = [f"{'Родитель' if role == 'user' else 'Помощник'}: {text}" for role, text in messages]
    return "\n".join(lines)[-4000:]


def reply_theme(messages: list[tuple[str, str]]) -> str:
    users = [text for role, text in messages if role == "user"]
    if not users or len(users[-1]) < 2:
        raise ValueError("short_draft")
    settings = get_settings()
    if settings.moderate_custom_themes:
        moderate_text("\n".join(users)[: _KEEP_TURNS * _TURN_LIMIT])
    if not settings.openai_api_key:
        return _fallback(len(users))
    data = complete_json("theme_chat", temperature=0.5, transcript=_transcript(messages))
    reply = str(data.get("reply") or "").strip()
    if len(reply) < 2:
        return _fallback(len(users))
    return reply[:400]


def _fallback(user_turns: int) -> str:
    return _FALLBACKS[min(user_turns - 1, len(_FALLBACKS) - 1)]


def clip_history(messages: list[tuple[str, str]]) -> list[tuple[str, str]]:
    clipped = [(role, text[:_TURN_LIMIT]) for role, text in messages if text]
    return clipped[-_KEEP_TURNS:]