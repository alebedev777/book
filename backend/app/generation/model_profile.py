"""Freeze generation settings at reservation, isolate concurrent requests."""

from contextlib import contextmanager
from contextvars import ContextVar

from app.config import get_settings

active_profile: ContextVar[dict | None] = ContextVar("book_models", default=None)


def models_for(mini: bool) -> dict:
    settings = get_settings()
    tier = "mini" if mini else "full"
    stages = ["text", "fast", "vision", "image"]
    if not mini:
        stages.extend(["portrait", "panorama"])
    return {stage: getattr(settings, f"{tier}_{stage}_model") for stage in stages}


@contextmanager
def use_models(profile):
    token = active_profile.set(profile)
    try:
        yield
    finally:
        active_profile.reset(token)
