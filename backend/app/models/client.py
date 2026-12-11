import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ClientInsight(Base):
    __tablename__ = "client_insights"
    __table_args__ = (UniqueConstraint("order_id", name="uq_client_insight_order"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("orders.id"))
    door_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    theme_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    problem_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClientProfile(Base):
    __tablename__ = "client_profiles"

    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.telegram_user_id"), primary_key=True
    )
    summary: Mapped[str] = mapped_column(Text, default="")
    themes: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    last_suggestion_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_suggestion_text: Mapped[str | None] = mapped_column(Text, nullable=True)


class ClientMessage(Base):
    __tablename__ = "client_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    text: Mapped[str] = mapped_column(Text)


class ClientThread(Base):
    """Один клиент — один форум-топик. После удаления топика обновляется эта же строка."""

    __tablename__ = "client_threads"
    __table_args__ = (
        UniqueConstraint("telegram_user_id", name="uq_client_threads_user"),
        UniqueConstraint("thread_id", name="uq_client_threads_thread"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    telegram_user_id: Mapped[int] = mapped_column(BigInteger)
    thread_id: Mapped[int] = mapped_column(BigInteger)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    reported_problem: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    sent_suggestion: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    topic_mark: Mapped[str | None] = mapped_column(String(16), nullable=True)
