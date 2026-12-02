import mimetypes

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import Response

from app.storage import download_bytes

router = APIRouter(prefix="/api", tags=["assets"])


def _content_type(key: str) -> str:
    guessed, _ = mimetypes.guess_type(key)
    return guessed or "application/octet-stream"


def _asset_key_allowed(key: str) -> bool:
    if ".." in key:
        return False
    return key.startswith("orders/") or key.startswith("characters/")


@router.get("/assets/{key:path}")
async def get_asset(key: str) -> Response:
    if not _asset_key_allowed(key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="not_found")
    try:
        data = download_bytes(key)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="not_found") from exc
    return Response(content=data, media_type=_content_type(key))