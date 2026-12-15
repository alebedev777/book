from app.config import get_settings
from app.llm_json import complete_json

_FALLBACKS = (
    "Что именно случилось с ребёнком в этот день?",
    "Что ребёнок почувствовал или сделал в тот момент?",
    "Какого маленького изменения вы хотите для него к концу книги?",
)
_KEEP_TURNS = 12
_TURN_LIMIT = 2000
MAX_QUESTIONS = 3
_DONE = "Спасибо, фактуры достаточно. Можно нажать «Дальше» — я передам в книгу ваши слова и ответы из диалога."


def _transcript(messages: list[tuple[str, str]]) -> str:
    lines = [f"{'Родитель' if role == 'user' else 'Помощник'}: {text}" for role, text in messages]
    return "\n".join(lines)[-4000:]


def reply_theme(messages: list[tuple[str, str]]) -> str:
    users = [text for role, text in messages if role == "user"]
    if not users or len(users[-1]) < 2:
        raise ValueError("short_draft")
    questions_asked = sum(role == "assistant" for role, _ in messages)
    if questions_asked >= MAX_QUESTIONS:
        return _DONE
    settings = get_settings()
    if not settings.openai_api_key:
        return _fallback(len(users))
    data = complete_json(
        "theme_chat",
        temperature=0.5,
        transcript=_transcript(messages),
        question_number=questions_asked + 1,
        max_questions=MAX_QUESTIONS,
    )
    reply = str(data.get("reply") or "").strip()
    if len(reply) < 2:
        return _fallback(len(users))
    return reply[:400]


def _fallback(user_turns: int) -> str:
    return _FALLBACKS[min(user_turns - 1, len(_FALLBACKS) - 1)]


def clip_history(messages: list[tuple[str, str]]) -> list[tuple[str, str]]:
    clipped = [(role, text[:_TURN_LIMIT]) for role, text in messages if text]
    return clipped[-_KEEP_TURNS:]
