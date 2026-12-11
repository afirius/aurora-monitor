import unittest
from datetime import datetime, timezone

from usage_limits import _antigravity_weekly, _codex_weekly


class WeeklyLimitTests(unittest.TestCase):
    def test_codex_identifies_the_week_by_duration_in_either_window(self):
        reset = datetime(2026, 12, 17, 19, tzinfo=timezone.utc)
        weekly = dict(windowDurationMins=10080, usedPercent=27, resetsAt=reset.timestamp())
        five_hours = dict(windowDurationMins=300, usedPercent=68, resetsAt=reset.timestamp())
        for primary, secondary in ((weekly, None), (five_hours, weekly)):
            limit = _codex_weekly({'rateLimits': {'primary': primary, 'secondary': secondary}})
            self.assertEqual((limit.remaining, limit.resets_at), (73, reset))
        self.assertIsNone(_codex_weekly({'rateLimits': {'primary': five_hours}}))

    def test_antigravity_uses_the_lowest_weekly_group_and_its_reset(self):
        reset = '2026-12-13T07:00:00Z'
        groups = [
            {'buckets': [dict(window='weekly', remaining_fraction=.9, reset_time='2026-12-15T07:00:00Z')]},
            {'buckets': [dict(window='weekly', remaining_fraction=.32, reset_time=reset),
                         dict(window='5h', remaining_fraction=.02, reset_time='2026-12-11T07:00:00Z')]},
        ]
        limit = _antigravity_weekly({'command': {'data': {'groups': groups}}})
        self.assertEqual(limit.remaining, 32)
        self.assertEqual(limit.resets_at, datetime.fromisoformat(reset))
