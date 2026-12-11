from __future__ import annotations

import datetime as dt
import unittest

from speediance_mcp.tools import body, coaching
from tests import fixtures as fx
from tests.helpers import api_error, make_app


def local(ts):
    return dt.datetime.fromtimestamp(ts)


class TestBodyComposition(unittest.TestCase):
    def test_readings_in_plain_names(self):
        app, _ = make_app(self)
        got = body.get_body_composition(app)
        self.assertEqual(got["count"], 2)
        self.assertEqual(got["displayUnit"], "lb")
        latest = got["latest"]
        when = local(1786644000)
        self.assertEqual((latest["date"], latest["time"]), (when.date().isoformat(), when.strftime("%H:%M")))
        self.assertEqual(latest["id"], "900000000000002")
        self.assertEqual((latest["weight"], latest["bodyFatPct"], latest["fatMass"], latest["leanMass"]),
                         (201.3, 24.1, 48.5, 152.8))
        self.assertEqual((latest["skeletalMuscle"], latest["visceralFat"], latest["bmr"]), (88.0, 9.0, 1750.0))
        self.assertEqual(latest["girths"], {"waist": 36.0, "hip": 39.5})     # blank chest left out
        self.assertNotIn("macAddress", latest)
        older = got["readings"][1]
        self.assertEqual((older["weight"], older["bmi"], older["girths"]), (203.5, None, {}))

    def test_staleness(self):
        app, _ = make_app(self)
        got = body.get_body_composition(app)
        expected = (fx.TODAY - local(1786644000).date()).days
        self.assertEqual(got["daysSinceLast"], expected)
        self.assertTrue(got["stale"])

    def test_fresh_reading_is_not_stale(self):
        routes = fx.standard_routes()
        ts = int(dt.datetime.combine(fx.TODAY - dt.timedelta(days=3), dt.time(7)).timestamp())
        routes[("GET", fx.BODY_PATH)] = fx.body_route([{**fx.BODY_READINGS[0], "createTimestamp": ts}])
        app, _ = make_app(self, routes)
        got = body.get_body_composition(app)
        self.assertEqual((got["daysSinceLast"], got["stale"]), (3, False))

    def test_pages_until_short_page(self):
        many = [{**fx.BODY_READINGS[1], "measId": i, "createTimestamp": 1785434400 - i * 86400} for i in range(120)]
        routes = fx.standard_routes()
        routes[("GET", fx.BODY_PATH)] = fx.body_route(many)
        app, fake = make_app(self, routes)
        got = body.get_body_composition(app, limit=5)
        self.assertEqual((got["count"], len(got["readings"])), (120, 5))
        self.assertEqual(len(fake.calls("GET", fx.BODY_PATH)), 3)

    def test_no_scale(self):
        routes = fx.standard_routes()
        routes[("GET", fx.BODY_PATH)] = []
        app, _ = make_app(self, routes)
        got = body.get_body_composition(app)
        self.assertEqual((got["count"], got["latest"], got["daysSinceLast"], got["stale"]), (0, None, None, True))

    def test_utc_create_time_used_when_no_timestamp(self):
        raw = {"measId": 9, "weight": 200, "createTime": "2026-08-13 03:00:00"}
        expected = dt.datetime(2026, 8, 13, 3, tzinfo=dt.timezone.utc).astimezone()
        self.assertEqual(body.reading(raw)["date"], expected.date().isoformat())


class TestSnapshotWeighIn(unittest.TestCase):
    def test_snapshot_says_when_bodyweight_was_measured(self):
        app, _ = make_app(self)
        weigh_in = coaching.get_athlete_snapshot(app)["profile"]["lastWeighIn"]
        self.assertEqual(weigh_in["weight"], 201.3)
        self.assertEqual(weigh_in["date"], local(1786644000).date().isoformat())
        self.assertTrue(weigh_in["stale"])

    def test_snapshot_survives_scale_errors(self):
        routes = fx.standard_routes()
        routes[("GET", fx.BODY_PATH)] = api_error(10, "参数错误")
        app, _ = make_app(self, routes)
        self.assertIsNone(coaching.get_athlete_snapshot(app)["profile"]["lastWeighIn"])


if __name__ == "__main__":
    unittest.main()
