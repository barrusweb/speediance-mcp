from __future__ import annotations

import datetime as dt
import unittest

from speediance_mcp.speediance.client import Rejected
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


    def test_a_night_with_sleep_hrv_and_readiness(self):
        app, fake = make_app(self)
        day = fx.TODAY - dt.timedelta(days=1)
        got = recovery.night(app, day)
        self.assertEqual(got["sleep"], {
            "score": 64, "asleepMinutes": 330, "inBedMinutes": 350, "bedtime": f"{day}T00:30", "wake": f"{day}T06:30",
            "stageMinutes": {"awake": 30, "rem": 60, "light": 210, "deep": 60},
            "scoreParts": {"duration": 25, "quality": 20, "regularity": 12, "efficiency": 7},
            "goalMinutes": 450, "comment": "Too short."})
        self.assertEqual((got["hrv"], got["recoveryScore"]), (32.5, 55.0))
        self.assertEqual(got["condition"], {"score": 61.5, "fitness": 100.0, "fatigue": 70.0, "trainingStatus": 0.6})
        self.assertEqual(fake.calls("GET", fx.SLEEP_PATH)[0].url.params["dateStr"], day.isoformat())

    def test_a_bedtime_before_midnight_is_on_the_day_before(self):
        app, _ = make_app(self)
        got = recovery.night(app, fx.TODAY)
        self.assertEqual((got["sleep"]["bedtime"], got["sleep"]["wake"]),
                         (f"{fx.TODAY - dt.timedelta(days=1)}T22:50", f"{fx.TODAY}T06:40"))
        self.assertIsNone(got["condition"])          # the server's code 500: no value yet
        self.assertIsNone(got["hrv"])

    def test_an_empty_night(self):
        app, _ = make_app(self)
        got = recovery.night(app, fx.TODAY - dt.timedelta(days=5))
        self.assertEqual(got, {"date": (fx.TODAY - dt.timedelta(days=5)).isoformat(), "sleep": None, "hrv": None,
                               "recoveryScore": None, "condition": None})

    def test_other_errors_reading_a_night_are_raised(self):
        routes = fx.standard_routes()
        routes[("GET", fx.CONDITION_PATH)] = api_error(10, "bad parameter")
        app, _ = make_app(self, routes)
        with self.assertRaises(Rejected):
            recovery.night(app, fx.TODAY)

if __name__ == "__main__":
    unittest.main()
