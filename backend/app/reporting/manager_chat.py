from app.config import get_settings
from app.support.thread_topic import GENERAL_TOPIC_ID


def manager_chat_id() -> int:
    settings = get_settings()
    chat = int(settings.manager_chat_id or 0)
    if chat:
        return chat
    return int(settings.feedback_chat_id or 0)


def thread_id(raw: int) -> int | None:
    """0 — General в форуме; None — обычный чат без тредов."""
    value = int(raw or 0)
    if value < 0:
        return None
    if value == 0:
        return GENERAL_TOPIC_ID
    return value


def digest_thread_id() -> int | None:
    """Логический тред сводки для сопоставления входящих сообщений."""
    return thread_id(get_settings().manager_digest_thread_id)


def outbound_thread_id(raw: int) -> int | None:
    """message_thread_id для Bot API. General (0 в конфиге) — не передаём: id=1 даёт thread not found."""
    value = int(raw or 0)
    if value <= 0:
        return None
    return value


def digest_outbound_thread_id() -> int | None:
    return outbound_thread_id(get_settings().manager_digest_thread_id)


def ops_queue_outbound_thread_id() -> int | None:
    return outbound_thread_id(get_settings().manager_ops_queue_thread_id)


def ops_print_outbound_thread_id() -> int | None:
    return outbound_thread_id(get_settings().manager_ops_print_thread_id)


def thread_matches_digest(message_thread_id: int | None, *, digest: int | None = None) -> bool:
    """Совпадение с тредом сводки. General (1): Telegram иногда шлёт thread_id=None."""
    if digest is None:
        digest = digest_thread_id()
    if digest is None:
        return message_thread_id is None
    if digest == GENERAL_TOPIC_ID:
        return message_thread_id is None or int(message_thread_id) == GENERAL_TOPIC_ID
    return message_thread_id is not None and int(message_thread_id) == digest


def ops_queue_thread_id() -> int | None:
    return thread_id(get_settings().manager_ops_queue_thread_id)


def ops_print_thread_id() -> int | None:
    return thread_id(get_settings().manager_ops_print_thread_id)


def manager_admin_ids() -> set[int]:
    raw = (get_settings().manager_admin_ids or "").strip()
    if not raw:
        return set()
    return {int(part.strip()) for part in raw.split(",") if part.strip().isdigit()}