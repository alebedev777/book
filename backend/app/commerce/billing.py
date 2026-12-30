import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Character, CreditLedger, LedgerReason, Order, Payment, User
from app.commerce.store import singles


class BillingError(ValueError):
    pass


def format_rub(amount_minor: int) -> str:
    rub, kop = divmod(int(amount_minor), 100)
    if kop:
        return f"{rub},{kop:02d} ₽"
    return f"{rub} ₽"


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


async def reserve_order_book(session: AsyncSession, telegram_user_id: int, order: Order) -> None:
    user = await session.get(User, telegram_user_id, with_for_update=True)
    if user is None:
        raise BillingError("no_credits")
    source = getattr(order, "source", None)
    if source == "single":
        available = await session.run_sync(singles, telegram_user_id)
        receipt = next((p for p, _ in available if p.details["heroes"] == [str(order.character_id)]), None)
        if not receipt:
            raise BillingError("no_credits")
        if receipt.product == "single":
            receipt.spent_on = order.id
        else:
            session.add(CreditLedger(
                telegram_user_id=telegram_user_id, payment_id=receipt.id, order_id=order.id,
                delta_books=-1, reason=LedgerReason.book_reserve,
            ))
        await session.flush()
        if order.character_id:
            character = await session.get(Character, order.character_id, with_for_update=True)
            if character:
                from app.characters.service import sync_family_setup
                await session.run_sync(sync_family_setup, character)
        return
    if source == "free" and not user.gift_available:
        raise BillingError("free_unavailable")
    if user.gift_available and source in (None, "free"):
        user.gift_available = False
        order.is_gift = True
        return
    await reserve_book(session, telegram_user_id, order.id)


async def reserve_book(session: AsyncSession, telegram_user_id: int, order_id: uuid.UUID) -> None:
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
    if getattr(order, "source", None) == "subscription":
        return False  # The failed issue stays attached to its date for manual retry.
    if getattr(order, "source", None) == "single":
        receipt = session.scalar(select(Payment).where(Payment.spent_on == order.id).with_for_update())
        refunded = False
        if receipt:
            receipt.spent_on = None
            refunded = True
        else:
            refunded = refund_reserved_book(session, order.telegram_user_id, order.id)
        if refunded and order.character_id:
            session.flush()
            character = session.get(Character, order.character_id)
            if character:
                from app.characters.service import sync_family_setup
                sync_family_setup(session, character)
        return refunded
    if not order.is_gift:
        return refund_reserved_book(session, order.telegram_user_id, order.id)
    locked = session.get(Order, order.id, with_for_update=True)
    if locked is None or locked.gift_refunded:
        return False
    user = session.get(User, locked.telegram_user_id, with_for_update=True)
    if user is None:
        return False
    user.gift_available = True
    locked.gift_refunded = True
    return True


def refund_reserved_book(session: Session, telegram_user_id: int, order_id: uuid.UUID) -> bool:
    reserved = session.scalar(
        select(CreditLedger).where(
            CreditLedger.order_id == order_id,
            CreditLedger.reason == LedgerReason.book_reserve,
        ).with_for_update()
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
    if reserved.payment_id is None:
        user.books_balance += 1
    session.add(
        CreditLedger(
            id=uuid.uuid4(),
            telegram_user_id=telegram_user_id,
            payment_id=reserved.payment_id,
            delta_books=1,
            amount_minor=0,
            reason=LedgerReason.book_refund,
            order_id=order_id,
        )
    )
    return True
