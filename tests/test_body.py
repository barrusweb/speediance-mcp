from __future__ import annotations

import datetime as dt
import unittest

from speediance_mcp import localtime
from speediance_mcp.tools import body, coaching
from tests import fixtures as fx
from tests.helpers import api_error, local_timezone, make_app


def local(ts):
    return localtime.from_timestamp(ts)       # the same zone the code under test uses


class TestScaleReadings(unittest.TestCase):
    def test_readings_in_plain_names(self):
        app, _ = make_app(self)
        got = body.get_body_composition(app)
        self.assertEqual((got["count"], got["displayUnit"]), (2, "lb"))
        latest = got["readings"][0]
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

    def test_pages_until_short_page(self):
        many = [{**fx.BODY_READINGS[1], "measId": i, "createTimestamp": 1785434400 - i * 86400} for i in range(120)]
        routes = fx.standard_routes()
        routes[("GET", fx.BODY_PATH)] = fx.body_route(many)
        app, fake = make_app(self, routes)
        got = body.get_body_composition(app, limit=5)
        self.assertEqual((got["count"], len(got["readings"])), (120, 5))
        self.assertEqual(len(fake.calls("GET", fx.BODY_PATH)), 3)

    def test_utc_create_time_used_when_no_timestamp(self):
        raw = {"measId": 9, "weight": 200, "createTime": "2026-08-13 03:00:00"}
        expected = dt.datetime(2026, 8, 13, 3, tzinfo=dt.timezone.utc).astimezone()
        self.assertEqual(body.reading(raw)["date"], expected.date().isoformat())


class TestWeights(unittest.TestCase):
    def setUp(self):
        local_timezone(self)                      # entry times are UTC; their local day depends on the zone

    def test_entries_from_every_source_cleaned(self):
        app, _ = make_app(self)
        got = body.weight_entries(app)
        self.assertEqual([(w["weight"], w["source"], w["resave"]) for w in got],
                         [(216.0, "entered in app", True),       # profile save repeating 216.0
                          (216.0, "health app", False),          # one import, two copies, kept once
                          (201.3, "entered in app", True),       # profile save repeating an older weight
                          (201.3, "scale", False),
                          (203.5, "scale", False)])              # the 140.0 typo is dropped
        self.assertEqual(got[1]["date"], local(1787227200).date().isoformat())
        self.assertEqual(len([w for w in got if w["weight"] == 216.0]), 2)

    def test_last_weigh_in_is_the_newest_real_entry(self):
        app, _ = make_app(self)
        last = body.get_body_composition(app)["lastWeighIn"]
        day = local(1787227200).date()
        self.assertEqual(last, {"date": day.isoformat(), "weight": 216.0, "source": "health app",
                                "daysOld": (fx.TODAY - day).days, "stale": False})

    def test_stale_after_fourteen_days(self):
        routes = fx.standard_routes()
        routes[("GET", fx.WEIGHTS_PATH)] = fx.weights_route(fx.WEIGHT_GROUPS[2:])
        app, _ = make_app(self, routes)
        last = body.latest_weigh_in(app)
        self.assertEqual((last["weight"], last["source"]), (201.3, "scale"))
        self.assertEqual(last["daysOld"], (fx.TODAY - local(1786644000).date()).days)
        self.assertTrue(last["stale"])

    def test_falls_back_to_scale_readings(self):
        routes = fx.standard_routes()
        routes[("GET", fx.WEIGHTS_PATH)] = api_error(10, "Parameter error.")
        app, _ = make_app(self, routes)
        got = body.get_body_composition(app)
        self.assertEqual(got["weights"], [])
        self.assertEqual((got["lastWeighIn"]["weight"], got["lastWeighIn"]["source"]), (201.3, "scale"))

    def test_nothing_at_all(self):
        routes = fx.standard_routes()
        routes[("GET", fx.WEIGHTS_PATH)] = []
        routes[("GET", fx.BODY_PATH)] = []
        app, _ = make_app(self, routes)
        got = body.get_body_composition(app)
        self.assertEqual((got["lastWeighIn"], got["weights"], got["readings"]), (None, [], []))


class TestSnapshotWeighIn(unittest.TestCase):
    def test_snapshot_says_when_bodyweight_was_measured(self):
        app, _ = make_app(self)
        weigh_in = coaching.get_athlete_snapshot(app)["profile"]["lastWeighIn"]
        self.assertEqual((weigh_in["weight"], weigh_in["source"], weigh_in["stale"]), (216.0, "health app", False))

    def test_snapshot_survives_scale_errors(self):
        routes = fx.standard_routes()
        routes[("GET", fx.BODY_PATH)] = api_error(10, "参数错误")
        routes[("GET", fx.WEIGHTS_PATH)] = api_error(10, "参数错误")
        app, _ = make_app(self, routes)
        self.assertIsNone(coaching.get_athlete_snapshot(app)["profile"]["lastWeighIn"])


if __name__ == "__main__":
    unittest.main()
