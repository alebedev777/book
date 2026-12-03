import base64
import time

import httpx
from openai import BadRequestError

from app.config import get_settings
from app.observability import observe
from app.openai_client import get_openai_client
from app.llm_json import chat_message_content
from app.prompts import compile_text
from app.schemas import CastMember


def _photo_data_url(photo_bytes: bytes, mime: str = "image/jpeg") -> str:
    b64 = base64.standard_b64encode(photo_bytes).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _input_references(references: list[bytes]) -> list[dict]:
    return [
        {"type": "image_url", "image_url": {"url": _photo_data_url(ref)}}
        for ref in references
    ]


def _decode_image_item(item) -> bytes:
    if isinstance(item, dict):
        if item.get("b64_json"):
            return base64.standard_b64decode(item["b64_json"])
        if item.get("url"):
            r = httpx.get(item["url"], timeout=120)
            r.raise_for_status()
            return r.content
    else:
        if item.b64_json:
            return base64.standard_b64decode(item.b64_json)
        if item.url:
            r = httpx.get(item.url, timeout=120)
            r.raise_for_status()
            return r.content
    raise RuntimeError("image_empty")


def _request_image(
    prompt: str,
    *,
    references: list[bytes],
    aspect_ratio: str = "1:1",
    size: str = "1024x1024",
) -> bytes:
    settings = get_settings()
    extra: dict = {
        "aspect_ratio": aspect_ratio,
        "output_format": "jpeg",
    }
    if references:
        extra["input_references"] = _input_references(references)

    if settings.openai_base_url:
        url = f"{settings.openai_base_url.rstrip('/')}/images"
        payload: dict = {
            "model": settings.openai_image_model,
            "prompt": prompt,
            "n": 1,
            **extra,
        }
        response = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=180.0,
        )
        response.raise_for_status()
        data = response.json()
        if err := data.get("error"):
            msg = err.get("message") if isinstance(err, dict) else str(err)
            raise RuntimeError(msg or "image_api_error")
        items = data.get("data") or []
        if not items:
            raise RuntimeError("image_empty")
        return _decode_image_item(items[0])

    client = get_openai_client()
    result = client.images.generate(
        model=settings.openai_image_model,
        prompt=prompt,
        size=size,
        quality="medium",
        extra_body=extra if extra else None,
    )
    if not result.data:
        raise RuntimeError("image_empty")
    return _decode_image_item(result.data[0])


_VISION_USER_TEXT = (
    "Reference photo for the main hero of a children's storybook. "
    "The hero in the book is a child of {age} years old, even if the photo shows an adult. "
    "Write a character bible for illustrators: hair (color, length, texture), "
    "face shape, eyebrows, eyes, skin tone, nose, ears, "
    "clothing colors in the photo, and any distinctive features to keep. "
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


@observe(name="hero_reference")
def generate_hero_reference(
    *,
    style_prompt: str,
    character_bible: str,
    photo_reference: bytes,
    child_age: int | None = None,
    size: str = "1024x1024",
) -> bytes:
    age = child_age if child_age else 5
    prompt = (
        f"{style_prompt}. "
        "Children's storybook character reference sheet: one child, full length, standing on a simple ground, "
        "feet included, plain soft background, no room and no story action. "
        "Not a bust, not a close-up, not a portrait crop. "
        "Gentle off-camera gaze — not a selfie, not looking into the lens. "
        f"MANDATORY AGE: draw a child who is {age} years old. "
        "If under 7: preschool proportions, large head, short body, round cheeks, small hands. "
        "Not a teenager, not an adult. "
        f"Character: {character_bible or 'a friendly child hero'}. "
        "Match hair, eyes, skin tone, and clothes from the reference photo. "
        "Do not copy the photo's crop, pose, or background. "
        "No text, no watermark, wholesome, child-safe."
    )
    return _request_image(prompt, references=[photo_reference], size=size)


def _cast_age_line(member: CastMember, child_age: int) -> str:
    if member.kind == "animal":
        return "This is the animal named in the description, not a person and not a human child."
    if member.kind == "adult":
        return "This person is an adult, with adult proportions. Not a child."
    return (
        f"Draw the age named in the description. If none is named, this child is {child_age} years old. "
        "If under 7: preschool proportions, large head, short body, round cheeks, small hands."
    )


@observe(name="cast_reference")
def generate_cast_reference(
    member: CastMember,
    *,
    style_prompt: str,
    child_age: int | None = None,
    size: str = "1024x1024",
) -> bytes:
    age = child_age if child_age else 5
    prompt = (
        f"{style_prompt}. "
        "Children's storybook character reference sheet: one figure, full length, standing on a simple ground, "
        "feet included, plain soft background, no room, no story action, no other people. "
        "Not a bust, not a close-up, not a portrait crop. "
        "Gentle off-camera gaze. This sheet is likeness only. "
        f"{_cast_age_line(member, age)} "
        f"{member.name}, {member.who}. {member.look} "
        "No text, no watermark, wholesome, child-safe."
    )
    return _request_image(prompt, references=[], size=size)


def select_references(
    cast: list[CastMember],
    in_frame: list[str],
    sheets: dict[str, bytes],
) -> tuple[str, list[bytes]]:
    """Текст и листы только тех, кто стоит в этом кадре, в одном порядке."""
    by_id = {member.id: member for member in cast}
    lines: list[str] = []
    images: list[bytes] = []
    for member_id in in_frame:
        member = by_id.get(member_id)
        if member is None or not member.on_stage:
            continue
        sheet = sheets.get(member.id)
        if sheet is None:
            lines.append(
                f"- {member.name} ({member.who}, {member.kind}). No sheet. Draw once from this description: {member.look}"
            )
            continue
        images.append(sheet)
        lines.append(
            f"{len(images)}. {member.name} ({member.who}, {member.kind}). "
            f"Attached image {len(images)} is this person and no one else. "
            f"Match face, hair, body, and clothes only. {member.look}"
        )
    if not lines:
        return "Only the people the scene names. Do not add anyone else.", []
    return "\n".join(lines), images


@observe(name="cover_image")
def generate_cover_image(
    *,
    style_prompt: str,
    references: list[bytes],
    child_age: int | None = None,
    scene: str = "",
    camera: str = "",
    likeness: str = "",
    palette: str = "",
    props: str = "",
    size: str = "1024x1024",
) -> bytes:
    age = child_age if child_age else 5
    prompt = compile_text(
        "image_cover",
        style=style_prompt,
        age=str(age),
        props=props or "the objects named in the scene",
        palette=palette or "a warm harmonious storybook palette",
        camera=camera.strip() or "A viewpoint that shows this story's turn, not a portrait.",
        likeness=likeness or "Only the people named in the scene.",
        scene=(scene or "the hero in the world of the story").strip(),
    )
    return _request_image(
        prompt,
        references=references,
        aspect_ratio="3:4",
        size=size,
    )


@observe(name="page_image")
def generate_page_image(
    *,
    style_prompt: str,
    illustration_scene: str,
    references: list[bytes],
    child_age: int | None = None,
    camera: str = "",
    likeness: str = "",
    palette: str = "",
    light: str = "",
    prop_state: str = "",
    props: str = "",
    size: str = "1024x1024",
) -> bytes:
    age = child_age if child_age else 5
    prompt = compile_text(
        "image_page",
        style=style_prompt,
        scene=(illustration_scene or "").strip(),
        age=str(age),
        camera=camera.strip() or "A viewpoint inside this moment, wide enough to read the action. Not a portrait.",
        likeness=likeness or "Only the people named in the scene.",
        palette=palette or "a warm harmonious storybook palette",
        light=light or "soft daylight",
        prop_state=prop_state or "as described in the scene",
        props=props or "the objects named in the scene",
    )
    return _request_image(prompt, references=references, size=size)