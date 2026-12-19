import time

from openai import BadRequestError

from app.config import get_settings
from app.image_transport import _photo_data_url
from app.llm_json import chat_message_content
from app.observability import observe
from app.openai_client import get_openai_client


_VISION_USER_TEXT = (
    "Reference photo for the main hero of a children's storybook. "
    "The hero in the book is a child of {age} years old, even if the photo shows an adult. "
    "Write a character bible for illustrators: hair (color, length, texture), "
    "face shape, eyebrows, eyes, skin tone, nose, ears, "
    "and distinctive facial features. Omit clothing, accessories, props and background. "
    "State that the drawn hero is {age} years old with preschool proportions "
    "if under 7: large head, short body, round cheeks, small hands. "
    "Do not describe a teenager or an adult body. Omit facial hair. "
    "Do not use personal names. One dense paragraph in English."
)


def _is_vision_chat_model(name: str) -> bool:
    """Chat с картинкой; OPENAI_IMAGE_MODEL (flux и т.п.) сюда не подходит."""
    low = name.lower()
    if "flux" in low or "image-klein" in low or "dall-e" in low or "stable-diffusion" in low:
        return False
    if low.endswith("-image") or "/image" in low:
        return False
    return True


def _vision_models() -> list[str]:
    """Только OPENAI_VISION_MODEL и OPENAI_CHAT_MODEL из .env (без подмены)."""
    settings = get_settings()
    models: list[str] = []
    for name in (settings.openai_vision_model, settings.openai_chat_model):
        name = (name or "").strip()
        if not name or name in models:
            continue
        if name == (settings.openai_vision_model or "").strip() and not _is_vision_chat_model(name):
            continue
        models.append(name)
    if not models:
        chat = (settings.openai_chat_model or "").strip()
        if chat:
            models.append(chat)
    return models


@observe(name="character_vision")
def describe_child_from_photo(
    photo_bytes: bytes,
    mime: str = "image/jpeg",
    *,
    child_age: int | None = None,
) -> str:
    client = get_openai_client()
    data_url = _photo_data_url(photo_bytes, mime)
    age = child_age if child_age else 5
    prompt_text = _VISION_USER_TEXT.format(age=age)
    messages = [
        {
            "role": "system",
            "content": (
                "Respond with one dense English paragraph only for illustrators. "
                "No lists, no step-by-step analysis, no markdown."
            ),
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt_text},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        },
    ]
    last_error: Exception | None = None
    for model in _vision_models():
        # RouterAI deepseek: без этого ответ уходит в reasoning, content пустой → vision_empty_message
        extra_body = (
            {"enable_thinking": False}
            if "deepseek" in model.lower()
            else None
        )
        for attempt in range(3):
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    max_tokens=2048,
                    extra_body=extra_body,
                )
                return chat_message_content(response, label="vision")
            except (RuntimeError, BadRequestError) as exc:
                last_error = exc
                low = str(exc).lower()
                if "not found" in low or "invalid model" in low or "unknown model" in low:
                    break
                if "empty" not in low:
                    raise
                time.sleep(1.0 + attempt)
    raise last_error or RuntimeError("vision_failed")
