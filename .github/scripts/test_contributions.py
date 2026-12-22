import unittest
from datetime import date, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

import contributions


def make_days(active, last=date(2026, 12, 19)):
    """Calendar from 2026-12-07 (Mon) through Saturday 2026-12-19, like GitHub's."""
    days = {}
    day = date(2026, 12, 7)
    while day <= last:
        days[day.isoformat()] = 1 if day.isoformat() in active else 0
        day += timedelta(days=1)
    return days


class StreaksTest(unittest.TestCase):
    def test_active_today_with_future_zero_cells_counts_as_current(self):
        # Today is Wed 2026-12-16; Thu-Sat cells exist but are zero (future).
        days = make_days({"2026-12-14", "2026-12-15", "2026-12-16"})
        current, start, *_ = contributions.streaks(days, today=date(2026, 12, 16))
        self.assertEqual(current, 3)
        self.assertEqual(start, "2026-12-14")

    def test_active_yesterday_still_current(self):
        days = make_days({"2026-12-14", "2026-12-15"})
        current, start, *_ = contributions.streaks(days, today=date(2026, 12, 16))
        self.assertEqual(current, 2)
        self.assertEqual(start, "2026-12-14")

    def test_ended_two_days_ago_resets_current_but_keeps_longest(self):
        days = make_days({"2026-12-13", "2026-12-14"})
        current, start, longest, *_ = contributions.streaks(days, today=date(2026, 12, 16))
        self.assertEqual(current, 0)
        self.assertIsNone(start)
        self.assertEqual(longest, 2)

    def test_future_dated_activity_counts_as_current(self):
        # Timezone-ahead commits can land on tomorrow's calendar cell.
        days = make_days({"2026-12-16", "2026-12-17"})
        current, *_ = contributions.streaks(days, today=date(2026, 12, 16))
        self.assertEqual(current, 2)

class BumpCardCacheTest(unittest.TestCase):
    def test_adds_query_to_bare_url(self):
        text = '<img src="https://raw.githubusercontent.com/U/U/cards/contributions.svg" />'
        out = contributions.bump_card_cache(text, "contributions.svg", "20261222")
        self.assertIn("contributions.svg?v=20261222", out)

    def test_replaces_existing_query_instead_of_appending(self):
        text = '<img src="https://raw.githubusercontent.com/U/U/cards/contributions.svg?v=20261220" />'
        out = contributions.bump_card_cache(text, "contributions.svg", "20261222")
        self.assertIn("contributions.svg?v=20261222", out)
        self.assertNotIn("20261220", out)
        self.assertEqual(out.count("?v="), 1)

    def test_only_touches_matching_card(self):
        text = (
            '<img src="https://raw.githubusercontent.com/U/U/cards/top-langs.svg?v=old" />'
            '<img src="https://raw.githubusercontent.com/U/U/cards/contributions.svg?v=old" />'
        )
        out = contributions.bump_card_cache(text, "contributions.svg", "20261222")
        self.assertIn("top-langs.svg?v=old", out)
        self.assertIn("contributions.svg?v=20261222", out)

    def test_zero_day_breaks_the_run(self):
        days = make_days({"2026-12-14", "2026-12-16"})
        current, start, longest, *_ = contributions.streaks(days, today=date(2026, 12, 16))
        self.assertEqual(current, 1)
        self.assertEqual(start, "2026-12-16")
        self.assertEqual(longest, 1)


if __name__ == "__main__":
    unittest.main()
