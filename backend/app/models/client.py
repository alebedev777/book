import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, UniqueConstraint, func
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
