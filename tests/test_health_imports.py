"""Phone-health imports: copies of one walk written by two phone apps are merged into one activity."""
import unittest

from speediance_mcp.tools._common import merge_health_imports
from tests.helpers import local_timezone


def rec(start, end, seconds, miles=0, calorie=0, **extra):
    return {"trainingId": None, "belongUserHealth": True, "startTime": start, "endTime": end,
            "trainingTime": seconds, "mileage": miles, "calorie": calorie, **extra}


class TestMergeHealthImports(unittest.TestCase):
    """Record time strings are UTC; output is local time (Denver here: UTC-7 in December, UTC-6 in August)."""

    def setUp(self):
        local_timezone(self)

    def test_two_apps_writing_the_same_walk_become_one(self):
        got = merge_health_imports([
            rec("2026-12-03 16:46:14", "2026-12-03 17:16:14", 1800, 2.808276),
            rec("2026-12-03 16:46:25", "2026-12-03 17:16:20", 1795, 1.335795),
            rec("2026-12-03 18:11:20", "2026-12-03 18:41:20", 1800, 2.826915, 4),
            rec("2026-12-03 18:11:30", "2026-12-03 18:41:30", 1800, 2.826915, 1),
        ])
        self.assertEqual(got, [
            {"title": "Phone health app activity", "minutes": 30, "calorie": 0, "source": "phone health app",
             "date": "2026-12-03", "start": "09:46", "end": "10:16", "distances": [1.34, 2.81], "records": 2},
            {"title": "Phone health app activity", "minutes": 30, "calorie": 4, "source": "phone health app",
             "date": "2026-12-03", "start": "11:11", "end": "11:41", "distanceMiles": 2.83, "records": 2},
        ])

    def test_a_copy_split_into_pieces_joins_the_walk_it_overlaps(self):
        got = merge_health_imports([
            rec("2026-12-08 15:30:25", "2026-12-08 15:37:13", 408, 0.61),
            rec("2026-12-08 15:31:00", "2026-12-08 16:00:15", 1755, 2.40),
            rec("2026-12-08 15:37:15", "2026-12-08 16:00:27", 1392, 2.16),
        ])
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["start"], got[0]["end"], got[0]["minutes"], got[0]["records"]),
                         ("08:30", "09:00", 30, 3))

    def test_separate_walks_and_untimed_records_stay_apart(self):
        got = merge_health_imports([
            rec("2026-12-07 20:31:12", "2026-12-07 20:41:14", 602),
            rec("2026-12-07 21:32:20", "2026-12-07 21:53:10", 1250, title="Walk"),
            {"trainingId": None, "belongUserHealth": True, "endTime": "2026-12-07 22:00:00", "calorie": 5},
        ])
        self.assertEqual([(a.get("start"), a["title"], a["date"]) for a in got],
                         [("13:31", "Phone health app activity", "2026-12-07"), ("14:32", "Walk", "2026-12-07"),
                          (None, "Phone health app activity", "2026-12-07")])
        self.assertNotIn("records", got[0])

    def test_end_time_comes_from_duration_when_missing(self):
        (walk,) = merge_health_imports([{"title": "Walk", "startTime": "2026-08-20 15:19:05", "trainingTime": 632}])
        self.assertEqual((walk["start"], walk["end"], walk["minutes"]), ("09:19", "09:29", 11))

    def test_timestamps_win_and_an_evening_walk_keeps_its_local_day(self):
        # 00:02 UTC on Dec 2 is 17:02 on Dec 1 in Denver; the timestamp says the same.
        (walk,) = merge_health_imports([rec("2026-12-02 00:02:13", "2026-12-02 00:15:43", 810,
                                            startTimestamp=1796169733, endTimestamp=1796170543)])
        self.assertEqual((walk["date"], walk["start"], walk["end"]), ("2026-12-01", "17:02", "17:15"))
        (walk,) = merge_health_imports([rec("2026-12-02 00:02:13", "2026-12-02 00:15:43", 810)])
        self.assertEqual((walk["date"], walk["start"]), ("2026-12-01", "17:02"))


if __name__ == "__main__":
    unittest.main()
