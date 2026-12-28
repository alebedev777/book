import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from app.commerce.billing import refund_order_book, reserve_order_book
from app.models import Order, User


class GiftBookTests(unittest.IsolatedAsyncioTestCase):
    async def test_gift_is_reserved_without_spending_balance(self):
        user = SimpleNamespace(gift_available=True, books_balance=2)
        order = SimpleNamespace(is_gift=False, id="order")
        session = SimpleNamespace(get=AsyncMock(return_value=user))
        await reserve_order_book(session, 42, order)
        self.assertFalse(user.gift_available)
        self.assertTrue(order.is_gift)
        self.assertEqual(user.books_balance, 2)
        session.get.assert_awaited_once_with(User, 42, with_for_update=True)

    def test_failed_gift_is_refunded_only_once(self):
        user = SimpleNamespace(gift_available=False)
        order = SimpleNamespace(id="order", telegram_user_id=42, is_gift=True, gift_refunded=False)
        session = Mock()
        session.get.side_effect = lambda model, *_args, **_kwargs: order if model is Order else user
        self.assertTrue(refund_order_book(session, order))
        self.assertTrue(user.gift_available)
        self.assertFalse(refund_order_book(session, order))
