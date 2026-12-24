from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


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
    free_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    video_balance: Mapped[int] = mapped_column(default=0, server_default="0")
    books_balance: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    books_purchased: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    amount_paid_minor: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    support_pending: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    bot_menu_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    ideas_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    ideas_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    ideas_interval_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gift_available: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
