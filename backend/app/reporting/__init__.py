"""Операционная отчётность для менеджерской группы Telegram."""

from app.reporting.digest import send_daily_digest, send_today_digest

__all__ = ["send_daily_digest", "send_today_digest"]