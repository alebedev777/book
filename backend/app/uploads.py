import io

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

from app.errors import AppError

MAX_UPLOAD = 10 * 1024 * 1024


async def photo_bytes(photo: UploadFile) -> bytes:
    raw = await photo.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise AppError(400, "file_too_large")
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width * source.height > 25_000_000:
                raise AppError(400, "file_too_large")
            source.thumbnail((1280, 1280))
            output = io.BytesIO()
            source.convert("RGB").save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise AppError(400, "invalid_image_type") from exc
