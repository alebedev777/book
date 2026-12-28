from __future__ import annotations

import random
import time


class SyncRateLimiter:
    """Simple spacing limiter targeting ~rate_per_sec messages."""

    def __init__(self, rate_per_sec: float) -> None:
        rate = max(rate_per_sec, 0.1)
        self._interval = 1.0 / rate
        self._last = 0.0

    def acquire(self) -> None:
        now = time.monotonic()
        delay = self._last + self._interval - now
        if delay > 0:
            time.sleep(delay)
        self._last = time.monotonic()


def retry_after_seconds(body: dict) -> float | None:
    params = body.get("parameters")
    if isinstance(params, dict):
        raw = params.get("retry_after")
        if raw is not None:
            try:
                return float(raw)
            except (TypeError, ValueError):
                pass
    description = str(body.get("description") or "").lower()
    if "retry after" in description:
        parts = description.split("retry after")
        if len(parts) > 1:
            token = parts[1].strip().split()[0]
            try:
                return float(token)
            except ValueError:
                return None
    return None


def is_rate_limited(body: dict) -> bool:
    if body.get("error_code") == 429:
        return True
    return retry_after_seconds(body) is not None


def sleep_retry_after(body: dict, *, cap: float = 120.0) -> None:
    delay = retry_after_seconds(body)
    if delay is None:
        delay = 1.0
    delay = min(max(delay, 0.5), cap) + random.uniform(0.05, 0.25)
    time.sleep(delay)