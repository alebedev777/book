import unittest
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.reporting.periods import previous_calendar_month, previous_calendar_week, week_before


class TestPeriodBounds(unittest.TestCase):
    def test_previous_week_is_mon_to_sun(self):
        tz = ZoneInfo("Europe/Moscow")
        anchor = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)  # Monday
        bounds = previous_calendar_week(anchor, tz)
        self.assertEqual(bounds.start.weekday(), 0)
        self.assertEqual((bounds.end - bounds.start).days, 7)
        prev = week_before(bounds)
        self.assertEqual((bounds.start - prev.start).days, 7)

    def test_previous_month(self):
        tz = ZoneInfo("Europe/Moscow")
        anchor = datetime(2026, 3, 15, 8, 0, tzinfo=UTC)
        bounds = previous_calendar_month(anchor, tz)
        self.assertEqual(bounds.start.month, 2)
        self.assertEqual(bounds.end.month, 3)
        self.assertEqual(bounds.end.day, 1)


if __name__ == "__main__":
    unittest.main()