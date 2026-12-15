import secrets
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import CreditLedger, LedgerReason, Order, Payment, PaymentStatus, ReferralReward, User

PACK_SIZES = (1, 5, 10)


class BillingError(ValueError):
    pass


def format_rub(amount_minor: int) -> str:
    rub, kop = divmod(int(amount_minor), 100)
    if kop:
        return f"{rub},{kop:02d} ₽"
    return f"{rub} ₽"


def pack_prices_minor() -> dict[int, int]:
    raw = get_settings().pack_prices_rub.strip()
    prices: dict[int, int] = {}
    if not raw:
        return prices
    for part in raw.split(","):
        piece = part.strip()
        if not piece or ":" not in piece:
            continue
        size_text, rub_text = piece.split(":", 1)
        size = int(size_text.strip())
        rub = int(rub_text.strip())
        if size in PACK_SIZES and rub >= 0:
            prices[size] = rub * 100
    return prices


def price_minor(pack_size: int) -> int:
    if pack_size not in PACK_SIZES:
        raise BillingError("invalid_pack")
    prices = pack_prices_minor()
    if pack_size not in prices:
        raise BillingError("prices_not_configured")
    return prices[pack_size]


def pack_button_label(pack_size: int) -> str:
    names = {1: "1 книга", 5: "5 книг", 10: "10 книг"}
    try:
        return f"{names[pack_size]} · {format_rub(price_minor(pack_size))}"
    except BillingError:
        return names[pack_size]


def referral_link(code: str, username: str | None = None) -> str | None:
    handle = (username if username is not None else get_settings().bot_username).strip().lstrip("@")
    if not handle or not code:
        return None
    return f"https://t.me/{handle}?start=ref_{code}"


async def allocate_referral_code(session: AsyncSession) -> str:
    for _ in range(8):
        code = secrets.token_hex(4)
        taken = await session.scalar(select(User.telegram_user_id).where(User.referral_code == code))
        if taken is None:
            return code
    raise BillingError("referral_code")


def purchase_entries(user: User, payment: Payment, *, provider: str | None = None) -> list[CreditLedger]:
    payment.status = PaymentStatus.paid
    payment.paid_at = datetime.now(UTC)
    if provider:
        payment.provider = provider
    user.books_balance += payment.pack_size
    user.books_purchased += payment.pack_size
    user.amount_paid_minor += payment.amount_minor
    return [
        CreditLedger(
            id=uuid.uuid4(),
            telegram_user_id=user.telegram_user_id,
            delta_books=payment.pack_size,
            amount_minor=payment.amount_minor,
            reason=LedgerReason.purchase,
            payment_id=payment.id,
        )
    ]


def referral_entries(referrer: User, referee: User, payment: Payment) -> list[ReferralReward | CreditLedger]:
    bonus = get_settings().referral_bonus_books
    referrer.books_balance += bonus
    return [
        ReferralReward(
            id=uuid.uuid4(),
            referrer_id=referrer.telegram_user_id,
            referee_id=referee.telegram_user_id,
            books_granted=bonus,
            payment_id=payment.id,
        ),
        CreditLedger(
            id=uuid.uuid4(),
            telegram_user_id=referrer.telegram_user_id,
            delta_books=bonus,
            amount_minor=0,
            reason=LedgerReason.referral_bonus,
            payment_id=payment.id,
        ),
    ]


async def create_pending_payment(session: AsyncSession, user: User, pack_size: int) -> Payment:
    if not get_settings().payments_enabled:
        raise BillingError("payments_disabled")
    amount = price_minor(pack_size)
    payment = Payment(
        id=uuid.uuid4(),
        telegram_user_id=user.telegram_user_id,
        pack_size=pack_size,
        amount_minor=amount,
        currency="RUB",
        status=PaymentStatus.pending,
        provider="manual",
    )
    session.add(payment)
    await session.commit()
    await session.refresh(payment)
    return payment


async def confirm_stub_payment(
    session: AsyncSession, payment_id: uuid.UUID, telegram_user_id: int
) -> tuple[Payment, User, int | None]:
    settings = get_settings()
    if not settings.payments_enabled:
        raise BillingError("payments_disabled")
    if not settings.payments_stub:
        raise BillingError("stub_disabled")
    payment = await session.get(Payment, payment_id, with_for_update=True)
    if payment is None or payment.telegram_user_id != telegram_user_id:
        raise BillingError("payment_not_found")
    user = await session.get(User, telegram_user_id, with_for_update=True)
    if user is None:
        raise BillingError("payment_not_found")
    if payment.status == PaymentStatus.paid:
        return payment, user, None
    if payment.status != PaymentStatus.pending:
        raise BillingError("payment_closed")

    referrer_id: int | None = None
    for entry in purchase_entries(user, payment, provider="stub"):
        session.add(entry)
    if user.referred_by_user_id and user.referred_by_user_id != user.telegram_user_id:
        already = await session.scalar(
            select(ReferralReward.id).where(ReferralReward.referee_id == user.telegram_user_id)
        )
        if already is None:
            referrer = await session.get(User, user.referred_by_user_id, with_for_update=True)
            if referrer is not None and referrer.telegram_user_id != user.telegram_user_id:
                for entry in referral_entries(referrer, user, payment):
                    session.add(entry)
                referrer_id = referrer.telegram_user_id
    await session.commit()
    await session.refresh(payment)
    await session.refresh(user)
    return payment, user, referrer_id


async def reserve_order_book(session: AsyncSession, telegram_user_id: int, order: Order) -> None:
    user = await session.get(User, telegram_user_id, with_for_update=True)
    if user is None:
        raise BillingError("no_credits")
    if user.gift_available:
        user.gift_available = False
        order.is_gift = True
        return
    await reserve_book(session, telegram_user_id, order.id)


async def reserve_book(session: AsyncSession, telegram_user_id: int, order_id: uuid.UUID) -> None:
    if not get_settings().payments_enabled:
        return
    already = await session.scalar(
        select(CreditLedger.id).where(
            CreditLedger.order_id == order_id,
            CreditLedger.reason == LedgerReason.book_reserve,
        )
    )
    if already is not None:
        return
    user = await session.get(User, telegram_user_id, with_for_update=True)
    if user is None or user.books_balance < 1:
        raise BillingError("no_credits")
    user.books_balance -= 1
    session.add(
        CreditLedger(
            id=uuid.uuid4(),
            telegram_user_id=telegram_user_id,
            delta_books=-1,
            amount_minor=0,
            reason=LedgerReason.book_reserve,
            order_id=order_id,
        )
    )


def refund_order_book(session: Session, order: Order) -> bool:
    if not order.is_gift:
        return refund_reserved_book(session, order.telegram_user_id, order.id)
    locked = session.get(Order, order.id, with_for_update=True, populate_existing=True)
    if locked is None or locked.gift_refunded:
        return False
    user = session.get(User, locked.telegram_user_id, with_for_update=True)
    if user is None:
        return False
    user.gift_available = True
    locked.gift_refunded = True
    return True


def refund_reserved_book(session: Session, telegram_user_id: int, order_id: uuid.UUID) -> bool:
    if not get_settings().payments_enabled:
        return False
    reserved = session.scalar(
        select(CreditLedger.id).where(
            CreditLedger.order_id == order_id,
            CreditLedger.reason == LedgerReason.book_reserve,
        )
    )
    if reserved is None:
        return False
    refunded = session.scalar(
        select(CreditLedger.id).where(
            CreditLedger.order_id == order_id,
            CreditLedger.reason == LedgerReason.book_refund,
        )
    )
    if refunded is not None:
        return False
    user = session.get(User, telegram_user_id, with_for_update=True)
    if user is None:
        return False
    user.books_balance += 1
    session.add(
        CreditLedger(
            id=uuid.uuid4(),
            telegram_user_id=telegram_user_id,
            delta_books=1,
            amount_minor=0,
            reason=LedgerReason.book_refund,
            order_id=order_id,
        )
    )
    return True


def billing_message(code: str) -> str:
    messages = {
        "no_credits": "На балансе нет книг. Оплатите пакет в боте.",
        "invalid_pack": "Такого пакета нет. Доступны 1, 5 и 10 книг.",
        "prices_not_configured": "Цены пакетов ещё не заданы.",
        "stub_disabled": "Подтверждение без платёжки выключено.",
        "payments_disabled": "Оплата сейчас отключена.",
        "payment_not_found": "Платёж не найден.",
        "payment_closed": "Этот платёж уже закрыт.",
        "referral_code": "Не удалось выдать реферальный код.",
    }
    return messages.get(code, code)
