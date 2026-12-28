from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select

from app.db import SyncSession
from app.models import User


def list_recipient_ids() -> list[int]:
    """All users who have ever used the bot. Segments can plug in here later."""
    with SyncSession() as session:
        return [int(value) for value in session.scalars(select(User.telegram_user_id)).all()]


class BroadcastAudience:
    def recipient_ids(self) -> Sequence[int]:
        return list_recipient_ids()