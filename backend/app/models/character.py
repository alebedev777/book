import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, LookStatus


class Character(Base):
    __tablename__ = "characters"
    __mapper_args__ = {"eager_defaults": True}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.telegram_user_id"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    photo_key: Mapped[str] = mapped_column(String(512))
    portraits: Mapped[dict | None] = mapped_column(JSONB)
    context: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    family_setup_open: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    character_bible: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    looks: Mapped[list["CharacterLook"]] = relationship(
        back_populates="character", cascade="all, delete-orphan"
    )


class CharacterLook(Base):
    __tablename__ = "character_looks"
    __table_args__ = (UniqueConstraint("character_id", "style_id", name="uq_character_style"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("characters.id", ondelete="CASCADE"), index=True
    )
    style_id: Mapped[str] = mapped_column(String(64))
    image_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[LookStatus] = mapped_column(
        Enum(LookStatus, name="look_status", native_enum=False),
        default=LookStatus.pending,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    character: Mapped[Character] = relationship(back_populates="looks")
