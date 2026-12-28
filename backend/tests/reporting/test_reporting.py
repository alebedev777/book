import unittest
import uuid
from datetime import UTC, datetime

from app.models import BookBasis, BookFormat, Order, OrderStatus
from app.orders.classify import apply_order_classification
from app.reporting.charts import render_movement_chart
from app.reporting.format_digest import format_daily_digest
from app.reporting.queries import DigestSnapshot, TrendBucket


class TestOrderClassification(unittest.TestCase):
    def test_gift_is_mini(self):
        order = Order(
            id=uuid.uuid4(),
            telegram_user_id=1,
            style_id="watercolor",
            child_name="M",
            source="free",
        )
        order.is_gift = True
        apply_order_classification(order)
        self.assertEqual(order.book_format, BookFormat.mini)
        self.assertEqual(order.book_basis, BookBasis.free)

    def test_subscription_is_full(self):
        order = Order(
            id=uuid.uuid4(),
            telegram_user_id=1,
            style_id="watercolor",
            child_name="M",
            source="subscription",
        )
        apply_order_classification(order)
        self.assertEqual(order.book_format, BookFormat.full)
        self.assertEqual(order.book_basis, BookBasis.subscription)


class TestMovementChart(unittest.TestCase):
    def test_chart_png(self):
        buckets = [
            TrendBucket("01.01", orders_done=3, orders_failed=0, new_users=1, revenue_test_minor=29900),
            TrendBucket("02.01", orders_done=1, orders_failed=1, new_users=0, revenue_test_minor=0),
        ]
        png = render_movement_chart(buckets, title="Test")
        self.assertTrue(png.startswith(b"\x89PNG"))


class TestDigestFormat(unittest.TestCase):
    def test_render_contains_kpis(self):
        snap = DigestSnapshot(
            period_label="28 дек 2026",
            health="🟢",
            orders_done=3,
            orders_failed=1,
            orders_in_flight=2,
            oldest_in_flight="40м",
            payments_test_minor=29900,
            payments_test_count=1,
        )
        text = format_daily_digest(snap)
        self.assertIn("3 готово", text)
        self.assertIn("1 сбой", text)
        self.assertIn("Экономика (тест)", text)


if __name__ == "__main__":
    unittest.main()