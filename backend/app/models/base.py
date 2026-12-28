import enum

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class OrderStatus(str, enum.Enum):
    pending = "pending"
    generating_text = "generating_text"
    generating_images = "generating_images"
    building_pdf = "building_pdf"
    done = "done"
    failed = "failed"


GENERATING_ORDER_STATUSES = (
    OrderStatus.generating_text,
    OrderStatus.generating_images,
    OrderStatus.building_pdf,
)
ACTIVE_ORDER_STATUSES = (OrderStatus.pending, *GENERATING_ORDER_STATUSES)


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


class BookFormat(str, enum.Enum):
    mini = "mini"
    full = "full"


class BookBasis(str, enum.Enum):
    free = "free"
    single = "single"
    subscription = "subscription"
    balance = "balance"
    gift = "gift"
