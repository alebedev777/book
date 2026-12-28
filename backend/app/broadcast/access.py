from __future__ import annotations

from app.reporting.manager_chat import digest_thread_id, manager_admin_ids, manager_chat_id


def broadcast_allowed(user_id: int | None, chat_id: int | None, thread_id: int | None) -> bool:
    if user_id is None or chat_id is None:
        return False
    admins = manager_admin_ids()
    if not admins or user_id not in admins:
        return False
    mgr = manager_chat_id()
    if not mgr or chat_id != mgr:
        return False
    digest = digest_thread_id()
    if digest is None:
        return thread_id is None
    return thread_id == digest