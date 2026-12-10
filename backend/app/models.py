import enum
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class OrderStatus(str, enum.Enum):
    pending = "pending"
    generating_text = "generating_text"
    generating_images = "generating_images"
    building_pdf = "building_pdf"
    done = "done"
    failed = "failed"


class LookStatus(str, enum.Enum):
    pending = "pending"
    ready = "ready"
    failed = "failed"


class PaymentStatus(str, enum.Enum):
    pending = "pending"
    paid = "paid"
    failed = "failed"


class DeliveryStatus(str, enum.Enum):
    pending = "pending"
    sending = "sending"
    sent = "sent"
    failed = "failed"


class LedgerReason(str, enum.Enum):
    purchase = "purchase"
    referral_bonus = "referral_bonus"
    book_reserve = "book_reserve"
    book_refund = "book_refund"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("referral_code", name="uq_users_referral_code"),)

    telegram_user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    first_name: Mapped[str] = mapped_column(String(128), default="")
    last_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    locale: Mapped[str] = mapped_column(String(8), default="ru", server_default="ru")
    referral_code: Mapped[str] = mapped_column(String(16))
    referred_by_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.telegram_user_id", name="fk_users_referred_by"), nullable=True
    )
    books_balance: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    books_purchased: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    amount_paid_minor: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.telegram_user_id"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    photo_key: Mapped[str] = mapped_column(String(512))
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


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.telegram_user_id"), index=True
    )
    pack_size: Mapped[int] = mapped_column(Integer)
    amount_minor: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8), default="RUB", server_default="RUB")
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, name="payment_status", native_enum=False),
        default=PaymentStatus.pending,
    )
    provider: Mapped[str] = mapped_column(String(32), default="manual", server_default="manual")
    provider_payment_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CreditLedger(Base):
    __tablename__ = "credit_ledger"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.telegram_user_id"), index=True
    )
    delta_books: Mapped[int] = mapped_column(Integer)
    amount_minor: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    reason: Mapped[LedgerReason] = mapped_column(
        Enum(LedgerReason, name="ledger_reason", native_enum=False)
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id"), nullable=True
    )
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ReferralReward(Base):
    __tablename__ = "referral_rewards"
    __table_args__ = (UniqueConstraint("referee_id", name="uq_referral_referee"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    referrer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_user_id"), index=True)
    referee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_user_id"))
    books_granted: Mapped[int] = mapped_column(Integer)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())