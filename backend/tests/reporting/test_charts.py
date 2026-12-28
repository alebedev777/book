import unittest

from app.reporting.charts import render_movement_chart
from app.reporting.queries import TrendBucket


class ChartRenderTests(unittest.TestCase):
    def test_render_movement_chart_returns_png(self) -> None:
        buckets = [
            TrendBucket(
                label="Пн",
                orders_done=2,
                orders_failed=0,
                new_users=1,
                revenue_test_minor=50000,
            ),
        ]
        try:
            png = render_movement_chart(buckets, title="Тест")
        except RuntimeError as exc:
            if "Chrome" in str(exc) or "Kaleido" in str(exc):
                self.skipTest(str(exc))
            raise
        self.assertGreater(len(png), 1000)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()