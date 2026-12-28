from app.models import BookBasis, BookFormat, Order


def apply_order_classification(order: Order) -> None:
    """Заполняет book_format и book_basis после резерва книги (is_gift может измениться)."""
    if order.is_gift:
        order.book_format = BookFormat.mini
        order.book_basis = BookBasis.gift if order.source not in (None, "free") else BookBasis.free
        return
    if order.source == "free":
        order.book_format = BookFormat.mini
        order.book_basis = BookBasis.free
        return
    order.book_format = BookFormat.full
    if order.source == "subscription":
        order.book_basis = BookBasis.subscription
    elif order.source == "single":
        order.book_basis = BookBasis.single
    else:
        order.book_basis = BookBasis.balance