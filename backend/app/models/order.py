import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BookBasis, BookFormat, DeliveryStatus, OrderStatus


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    character_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("characters.id"), nullable=True, index=True
    )
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, name="order_status", native_enum=False),
        default=OrderStatus.pending,
    )
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str | None] = mapped_column(String(16))
    request_key: Mapped[str | None] = mapped_column(String(128), unique=True)
    model_profile: Mapped[dict | None] = mapped_column(JSONB)
    deliver_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    print_key: Mapped[str | None] = mapped_column(String(512))
    video_state: Mapped[str | None] = mapped_column(String(16))
    is_gift: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    gift_refunded: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    book_format: Mapped[BookFormat | None] = mapped_column(
        Enum(BookFormat, name="book_format", native_enum=False),
        nullable=True,
    )
    book_basis: Mapped[BookBasis | None] = mapped_column(
        Enum(BookBasis, name="book_basis", native_enum=False),
        nullable=True,
    )

    theme_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    custom_theme: Mapped[str | None] = mapped_column(String(500), nullable=True)
    door_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    style_id: Mapped[str] = mapped_column(String(64))
    child_name: Mapped[str] = mapped_column(String(100))
    child_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    story_problem: Mapped[str | None] = mapped_column(Text, nullable=True)
    theme_voice_keys: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    story_register: Mapped[str] = mapped_column(String(16), default="life", server_default="life")
    story_who: Mapped[str | None] = mapped_column(String(160), nullable=True)
    story_scene: Mapped[str | None] = mapped_column(String(160), nullable=True)
    locale: Mapped[str] = mapped_column(String(8), default="ru")

    photo_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    pdf_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    cover_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    preview_keys: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    child_context: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    story_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    character_bible: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(32), default="v2")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        Enum(DeliveryStatus, name="delivery_status", native_enum=False),
        default=DeliveryStatus.pending,
        server_default=DeliveryStatus.pending.value,
    )
    delivery_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
