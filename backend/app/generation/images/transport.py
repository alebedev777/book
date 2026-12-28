import base64

import httpx

from app.config import get_settings
from app.generation.llm.model_profile import active_profile
from app.generation.llm.openai_client import get_openai_client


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


def request_image(
    prompt: str,
    *,
    references: list[bytes],
    stage: str = "image",
    aspect_ratio: str = "1:1",
    size: str = "1024x1024",
) -> bytes:
    settings = get_settings()
    profile = active_profile.get()
    model = profile.get(stage, profile["image"]) if profile else settings.openai_image_model
    extra: dict = {
        "aspect_ratio": aspect_ratio,
        "output_format": "jpeg",
    }
    if references:
        extra["input_references"] = _input_references(references)

    if settings.openai_base_url:
        url = f"{settings.openai_base_url.rstrip('/')}/images"
        payload: dict = {
            "model": model,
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

    client = get_openai_client().with_options(max_retries=0)
    result = client.images.generate(
        model=model,
        prompt=prompt,
        size=size,
        quality="medium",
        extra_body=extra if extra else None,
    )
    if not result.data:
        raise RuntimeError("image_empty")
    return _decode_image_item(result.data[0])

