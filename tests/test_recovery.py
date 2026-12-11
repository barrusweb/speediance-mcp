from __future__ import annotations

import datetime as dt
import unittest

from speediance_mcp.tools import coaching, recovery
from tests import fixtures as fx
from tests.helpers import api_error, make_app


class TestRecovery(unittest.TestCase):
    def test_daily_signals_and_load(self):
        app, fake = make_app(self)
        got = recovery.get_recovery(app, days=14)
        today = fx.TODAY.isoformat()
        self.assertEqual(got["daily"][0], {"date": today, "restingHeartRate": 68.0, "respiratoryRate": 14.4,
                                           "skinTemperature": 41.79, "trainingLoad": 160, "loadRangeMin": 10,
                                           "loadRangeMax": 120, "sessions": 1})
        self.assertEqual(len(got["daily"]), 14)
        self.assertEqual(got["restingHeartRate"], {"latest": 68.0, "latestDate": today, "average": 62.0,
                                                   "vsAverage": 6.0, "days": 7})
        self.assertEqual(got["trainingLoad"], {"last7Days": 220, "sessionsLast7Days": 2, "daysAboveRange": [today]})
        self.assertEqual(got["baseline"]["restingHeartRate"], {"hasBaseline": False, "missingDays": 4})
        self.assertEqual(got["units"]["trainingLoad"], "TRIMP")
        self.assertEqual(len(fake.calls("GET", fx.LOAD_PATH)), 1)

    def test_long_windows_are_asked_in_chunks(self):
        app, fake = make_app(self)
        got = recovery.get_recovery(app, days=120)
        calls = fake.calls("GET", fx.LOAD_PATH)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0].url.params["startDate"], (fx.TODAY - dt.timedelta(days=119)).isoformat())
        self.assertEqual(got["trainingLoad"]["daysAboveRange"], [fx.TODAY.isoformat()])

    def test_unreadable_parts_are_left_out(self):
        routes = fx.standard_routes()
        routes[("GET", fx.MONITOR_PATH)] = api_error(500, "server error")
        app, _ = make_app(self, routes)
        got = recovery.get_recovery(app, days=7)
        self.assertIsNone(got["restingHeartRate"])
        self.assertEqual(got["trainingLoad"]["last7Days"], 220)

    def test_snapshot_carries_a_recovery_summary(self):
        app, _ = make_app(self)
        got = coaching.get_athlete_snapshot(app)["recovery"]
        self.assertEqual((got["restingHeartRate"]["vsAverage"], got["trainingLoad"]["last7Days"]), (6.0, 220))

    def test_snapshot_without_recovery_data(self):
        routes = fx.standard_routes()
        routes[("GET", fx.MONITOR_PATH)] = {}
        routes[("GET", fx.LOAD_PATH)] = []
        app, _ = make_app(self, routes)
        self.assertIsNone(coaching.get_athlete_snapshot(app)["recovery"])


if __name__ == "__main__":
    unittest.main()
