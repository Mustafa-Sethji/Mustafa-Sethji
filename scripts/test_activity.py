"""Offline checks. Run python3 -B -m unittest discover -s scripts."""
from datetime import date, timedelta
import unittest
from xml.etree import ElementTree

from activity import parse, render, stats


def sample(counts):
    return [(date(2025, 1, 1) + timedelta(days=i), n, min(n, 4)) for i, n in enumerate(counts)]


class ActivityTest(unittest.TestCase):
    def test_streaks_count_days(self):
        self.assertEqual(stats(sample([4, 1, 2, 0, 5])), (12, 1, 3))
        self.assertEqual(stats(sample([1, 1, 0])), (2, 0, 2))
        self.assertEqual(stats(sample([0, 0])), (0, 0, 0))

    def test_calendar_consistency(self):
        days = sample([0, 1, 1000] + [0]*362)
        source = '<h2 id="js-contribution-activity-description">1,001 contributions</h2>'
        for i, (day, count, level) in enumerate(days):
            key = f"contribution-day-component-{i}"
            number = f"{count:,}" if count else "No"
            noun = "contribution" if count == 1 else "contributions"
            source += (f'<td id="{key}" data-date="{day}" data-level="{level}"></td>'
                       f'<tool-tip for="{key}">{number} {noun} on {day}</tool-tip>')
        self.assertEqual(parse(source), days)
        with self.assertRaises(ValueError):
            parse(source.replace("1,001 contributions", "1,002 contributions"))
        with self.assertRaises(ValueError):
            parse(source.replace("2025-01-01", "2025-01-02"))

    def test_all_dates_render_once(self):
        days = sample([0, 2, 0, 1]*92)
        for mobile in (True, False):
            for motion in (True, False):
                root = ElementTree.fromstring(render(days, mobile, motion))
                labels = root.findall(".//{*}rect/{*}title")
                self.assertEqual([t.text.split()[0] for t in labels], [str(d) for d, _, _ in days])
                self.assertEqual(bool(root.findall(".//{*}use")), motion)
