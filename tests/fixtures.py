"""Synthetic Speediance data for tests. Shapes mirror the live API; values are invented."""

from __future__ import annotations

import copy
import datetime as dt

import httpx2

TODAY = dt.date(2026, 8, 31)

HISTORY_PATH = "/api/mobile/v2/report/userTrainingDataRecord"
STATS_PATH = "/api/app/actionLibraryGroup/userActionStatPage"
TEMPLATES_PATH = "/api/app/v4/customTrainingTemplate/appPage"
TEMPLATE_DETAIL_PATH = "/api/app/v3/customTrainingTemplate/detailByCode"
SAVE_TEMPLATE_PATH = "/api/app/v2/customTrainingTemplate"
DELETE_TEMPLATE_PATH = "/api/app/customTrainingTemplate"
RESERVE_PATH = "/api/app/templateReservation"
BODY_PATH = "/api/mobile/bodyFatMeasurement/page"
WEIGHTS_PATH = "/api/app/userBody/weightGroupByDate/list"
MONITOR_PATH = "/api/mobile/userHealth/monitor/index"
LOAD_PATH = "/api/mobile/userHealth/trainingLoad/dateRange"
SLEEP_PATH = "/api/mobile/userHealth/sleep"
NIGHT_PATH = "/api/mobile/userHealth/recovery/detailByDate"
CONDITION_PATH = "/api/mobile/userHealth/physicalCondition/detailByDate"
DETAIL = "/api/app/trainingInfo/"

PROFILE = {"appUserId": 1001, "email": "athlete@example.com", "sex": 1, "weight": 80.0,
           "weightUnit": 0, "height": 180, "birthday": "1990-05-01", "trainingDays": 42,
           "totalTrainingTime": 90000, "totalCapacity": 250000.0, "totalCalorie": 30000, "isWatch": 1}

HISTORY = [
    {"trainingId": 5000, "type": 5, "courseType": 0, "title": "Pull Day", "calorie": 320,
     "totalCapacity": 720.0, "totalEnergy": 0.0, "startTime": "2026-08-22 10:00:00", "trainingTime": 1800, "mileage": 0},
    {"trainingId": 5001, "type": 5, "courseType": 0, "title": "Pull Day", "calorie": 341,
     "totalCapacity": 7745.0, "totalEnergy": 0.0, "startTime": "2026-08-29 13:13:17", "trainingTime": 1949, "mileage": 0},
    {"trainingId": 6001, "type": 1, "courseType": 0, "title": "Free Lift", "calorie": 120,
     "totalCapacity": 2000.0, "totalEnergy": 0.0, "startTime": "2026-07-20 09:00:00", "trainingTime": 900, "mileage": 0},
    {"trainingId": 7001, "type": 2, "courseType": 2, "title": "Rowing Intervals", "calorie": 161,
     "totalCapacity": 0.0, "totalEnergy": 29580.29, "startTime": "2026-08-08 08:00:00", "trainingTime": 530, "mileage": 0},
    {"trainingId": 7002, "type": 7, "courseType": 0, "title": "Aerobic Rowing", "calorie": 150,
     "totalCapacity": 0.0, "totalEnergy": 60000.0, "startTime": "2026-08-10 08:00:00", "trainingTime": 600, "mileage": 0},
    # Dated outside every test window (see 6002 below) so it shifts no snapshot or stats
    # expectation; it is found directly by trainingId.
    {"trainingId": 7004, "type": 2, "courseType": 2, "title": "Rowing, nothing recorded", "calorie": 120,
     "totalCapacity": 0.0, "totalEnergy": 20000.0, "startTime": "2026-01-16 08:00:00", "trainingTime": 400, "mileage": 0},
    {"trainingId": None, "title": "Walk", "belongUserHealth": 1, "calorie": 30,
     "startTime": "2026-08-20 15:19:05", "trainingTime": 632},
    # Outside every existing test window (14/30/90-day snapshots, the 2026-08 stats/calendar range)
    # so it doesn't shift any of those expectations; found directly by trainingId regardless.
    {"trainingId": 6002, "type": 7, "courseType": 0, "title": "Standing Dumbbell Curl", "calorie": 40,
     "totalCapacity": 550.0, "totalEnergy": 0.0, "startTime": "2026-01-15 09:00:00", "trainingTime": 300, "mileage": 0},
]

CTT_5001 = [
    {"actionLibraryName": "Barbell Bent Over Row", "actionLibraryGroupId": 321, "completionMethod": 1,
     "finishedReps": [
         {"finishedCount": 12, "targetCount": 12, "time": 30, "maxHeartRate": 142.0,
          "trainingInfoDetail": {"weights": [30.0] * 12, "uuid": "hr-uuid-5001"}},
         {"finishedCount": 8, "targetCount": 8, "time": 25, "maxHeartRate": 0.0,
          "trainingInfoDetail": {"weights": [50.0] * 8}},
         {"finishedCount": 0, "targetCount": 8, "time": 0, "trainingInfoDetail": {"weights": []}},
     ]},
    {"actionLibraryName": "Cable Fly", "actionLibraryGroupId": 500, "completionMethod": 1,
     "finishedReps": [
         {"finishedCount": 10, "targetCount": 10, "time": 30,
          "trainingInfoDetail": {"weights": [48.5, 47.0, 30.5],   # derived force, NOT the resistance
                                 "leftWeights": [12.0, 12.0], "rightWeights": [12.5, 12.0, 12.0]}},
     ]},
]

CTT_5000 = [
    {"actionLibraryName": "Barbell Bent Over Row", "actionLibraryGroupId": 321, "completionMethod": 1,
     "finishedReps": [
         {"finishedCount": 12, "targetCount": 12, "time": 30, "trainingInfoDetail": {"weights": [30.0] * 12}},
         {"finishedCount": 8, "targetCount": 8, "time": 25, "trainingInfoDetail": {"weights": [45.0] * 8}},
     ]},
]

SUMMARY_5001 = {"trainingTime": 1949, "calorie": 341, "totalCapacity": 7745.0}

# A quick single-exercise strength session (type 7 via freeTraining, no cardio data): the
# freeTraining payload has no actionList at all, so the real per-set data only shows up at
# freeTrainingDetail, shaped like the list routes (actionLibraryName/finishedReps).
QUICK_6002 = {"id": 6002, "type": 7, "trainingTime": 300, "totalCapacity": 550.0, "calorie": 40,
              "uuid": "", "showHeartGraph": 0, "actionLibraryId": 9999, "name": "Standing Dumbbell Curl"}
QUICK_6002_DETAIL = [
    {"actionLibraryName": "Standing Dumbbell Curl", "actionLibraryGroupId": 950, "completionMethod": 1,
     "finishedReps": [
         {"finishedCount": 12, "targetCount": 12, "time": 20, "trainingInfoDetail": {"weights": [20.0] * 12}},
         {"finishedCount": 10, "targetCount": 12, "time": 18, "trainingInfoDetail": {"weights": [25.0] * 10}},
     ]},
]


def free_lift(session_total: float, set_capacity: float, weight: float) -> dict:
    return {"id": 6001, "type": 1, "totalCapacity": session_total, "trainingTime": 900, "calorie": 120,
            "uuid": "", "showHeartGraph": 0, "existBoatingSkiDataGraph": False,
            "actionList": [{"actionLibraryName": "Seated Barbell Row", "groupId": 424, "completionMethod": 1,
                            "setList": [
                                {"summary": {"finishedCount": 10, "weight": weight, "time": 40, "leftRight": 0,
                                             "maxHeartRate": 0.0, "totalCapacity": set_capacity}, "rawRepList": []},
                                {"summary": {"finishedCount": 10, "weight": weight, "time": 40, "leftRight": 0,
                                             "maxHeartRate": 0.0, "totalCapacity": set_capacity}, "rawRepList": []},
                            ]}]}


FREE_6001 = free_lift(2000.0, 1000.0, 100)          # lb account: sets sum to the session total
# kg account, as the live route returns it: each set's weight is already kg (45), but its capacity
# is 45 x 2.2 x 10 reps = 990, so the sets sum to 2.2x the session total (900 = 2 x 45 x 10).
FREE_KG_SCALED = free_lift(900.0, 990.0, 45)
FREE_MISMATCH = free_lift(1500.0, 1000.0, 100)      # reconciles neither way

ROWING_SUMMARY_7001 = {"trainingTime": 530, "totalDistance": 892.71, "calorie": 161, "totalEnergy": 29580.29,
                       "completionRate": 29.0, "rpe": 6, "existBoatingSkiDataGraph": True,
                       # Rowing has no watch recording, but still carries the uuid the telemetry
                       # route is keyed on — hence showHeartGraph 0 alongside a real uuid.
                       "uuid": "row-uuid-7001", "showHeartGraph": 0}

# Two programmed blocks: a 20-24 spm warm-up, then a 24-28 spm piece. The opening samples
# have spm 0 — the flywheel spinning up — exactly as the live route returns.
ROWING_GRAPH_7001 = {"id": "row-uuid-7001", "type": 2, "pointDataList": (
    [{"time": t, "spm": 0, "pace": 590.0, "power": 6, "resistance": 2,
      "minSpm": 20, "maxSpm": 24, "minResistance": 2, "maxResistance": 3} for t in (0, 3)]
    + [{"time": t, "spm": 22, "pace": 250.0, "power": 180, "resistance": 2,
        "minSpm": 20, "maxSpm": 24, "minResistance": 2, "maxResistance": 3} for t in (6, 9)]
    + [{"time": t, "spm": 26, "pace": 215.0, "power": 300, "resistance": 3,
        "minSpm": 24, "maxSpm": 28, "minResistance": 3, "maxResistance": 4} for t in (12, 15)])}

# Flagged as having telemetry, but the machine recorded none.
ROWING_SUMMARY_7004 = {"trainingTime": 400, "totalDistance": 700.0, "calorie": 120, "totalEnergy": 20000.0,
                       "completionRate": 50.0, "rpe": 5, "existBoatingSkiDataGraph": True,
                       "uuid": "row-uuid-7004", "showHeartGraph": 0}

AEROBIC_7002 = {"id": 7002, "type": 7, "trainingTime": 600, "totalDistance": 2000.0, "totalEnergy": 60000.0,
                "calorie": 150, "completionRate": 100.0, "rpe": 5, "uuid": "", "showHeartGraph": 0,
                "existBoatingSkiDataGraph": True, "actionList": []}

AEROBIC_INTERVALS = [
    {"actionLibraryName": "Aerobic Rowing", "actionLibraryGroupId": 900, "completionMethod": 2,
     "finishedReps": [
         {"finishedCount": 0, "targetCount": 0, "time": 300, "distance": 1000.0, "pace": 150.0, "spm": 24,
          "trainingInfoDetail": {}},
         {"finishedCount": 0, "targetCount": 0, "time": 300, "distance": 1000.0, "pace": 150.0, "spm": 26,
          "trainingInfoDetail": {}},
     ]},
]

HEART_RATE = [{"time": 0, "heartRate": 120}, {"time": 1, "heartRate": 0}, {"time": 2, "heartRate": 150}]
RANGE_STAT = {"trainingTime": 5400, "calorie": 900, "totalCapacity": 15000.0, "totalEnergy": 89580.29}

CALENDAR_2026_08 = [
    {"date": "2026-08-29", "isAllFinish": False, "isReservationDay": False, "trainingDailyGoal": {},
     "trainingPlanList": []},
    {"date": "2026-08-30", "isAllFinish": False, "isReservationDay": True, "trainingDailyGoal": {},
     "trainingPlanList": [{"type": 3, "title": "Pull Day", "isFinish": 0, "isReservation": True,
                           "code": "a" * 24, "templateId": 9001}]},
]

TABS = [{"id": 10, "name": "Training"}, {"id": 11, "name": "Row & Ski"}]
GROUPS_BY_TAB = {
    10: [{"trainingPartId2": 11, "actionLibraryGroupList": [{"id": g} for g in (321, 416, 294, 600, 700, 424, 610)]}],
    11: [{"trainingPartId2": 18, "actionLibraryGroupList": [{"id": 900}]}],
}


def _exercise(gid, title, *, tab="Training", accessories="4", body="Back", muscle="Lats",
               unilateral=0, completion=1, stat=0, cables=None, barbell=None):
    extra = {k: v for k, v in (("countType", cables), ("isBarbell", barbell)) if v is not None}
    return {**extra, "id": gid, "title": title, "tabName": tab, "accessories": accessories, "isLeftRight": unilateral,
            "completionMethod": completion, "dataStatType": stat, "recommendedWeight": 20.0,
            "context": f"How to do {title}.", "motionFeeling": "Squeeze at the top.",
            "img": f"https://example.test/{gid}.png",
            "mainMuscleGroupList": [{"muscleGroupName": muscle, "categoryName": body}],
            "auxiliaryMuscleGroupList": [{"muscleGroupName": "Rear Delts", "categoryName": "Shoulders"}],
            "actionLibraryList": [{"id": gid * 10, "videoPath": f"https://example.test/{gid}.mp4"}]}


LIBRARY = [
    _exercise(321, "Barbell Bent Over Row", cables=2, barbell=1),
    _exercise(416, "Seated Barbell Lat Pulldown", accessories="4,1"),
    _exercise(294, "Standing Barbell Biceps Curl", body="Arms", muscle="Biceps"),
    _exercise(600, "Single Arm Cable Row", accessories="5", unilateral=1),
    _exercise(700, "Vita Row", accessories="5", completion=5, stat=6),
    _exercise(900, "Aerobic Rowing", tab="Row & Ski", accessories="8", body="Full Body", muscle="Cardio",
              completion=2),
    _exercise(424, "Seated Barbell Row"),
    _exercise(610, "Incline Dual-Handle Chest Press", accessories="5,9", body="Chest", muscle="Pecs",
              cables=2, barbell=0),
]

ACCESSORIES = [
    {"id": 4, "name": "Barbell", "type": 0},
    {"id": 5, "name": "Handles", "type": 0},
    {"id": 1, "name": "Flat Bench", "type": 1},
    {"id": 8, "name": "AeroRow", "type": 1},
    {"id": 882627450798080, "name": "Handles", "type": 0},
]

STATS = {321: [
    {"dayStr": "2026-08-29", "totalCapacity": 1120.0, "maxWeight": 50.0, "minWeight": 30.0, "actionLibraryGroupId": 321},
    {"dayStr": "2026-08-22", "totalCapacity": 720.0, "maxWeight": 45.0, "minWeight": 30.0, "actionLibraryGroupId": 321},
]}

TEMPLATES = [{"id": 9001, "code": "a" * 24, "name": "Pull Day", "actionNum": 1, "durationMinute": 30}]
TEMPLATE_9001 = {"id": 9001, "code": "a" * 24, "name": "Pull Day", "durationMinute": 30,
                 "actionLibraryList": [{"sort": 1, "actionLibraryId": 3210, "title": "Barbell Bent Over Row",
                                        "templatePresetId": -1, "setsAndReps": "12,10", "weights": "30.0,40.0",
                                        "level": "0,0", "leftRight": "0,0", "breakTime2": "60,60"}]}

PROGRAMS = [{"id": 77, "name": "Strength Foundations", "description": "Eight weeks of basics.", "weekCount": 8,
             "weekTrainingFrequency": 3, "difficultyId": 1, "isPermission": True}]
PROGRAM_77 = {"id": 77, "name": "Strength Foundations", "weekCount": 8,
              "weekList": [{"name": "Week 1"}, {"name": "Week 2"}]}


def history_route(records):
    def handler(request):
        params = request.url.params
        start, end = params.get("startDate", "0000-00-00"), params.get("endDate", "9999-12-31")
        return [r for r in records if start <= str(r.get("startTime", ""))[:10] <= end]
    return handler


def batch_route(items):
    def handler(request):
        wanted = {int(x) for x in request.url.params.get_list("ids")}
        return [i for i in items if i["id"] in wanted]
    return handler


def stats_route(by_group):
    def handler(request):
        params = request.url.params
        rows = by_group.get(int(params["id"]), [])
        page, size = int(params.get("pageNo", 1)), int(params.get("pageSize", 50))
        return rows[(page - 1) * size: page * size]
    return handler


# Two Smart Scale readings, newest first as the app lists them. createTime is UTC.
BODY_READINGS = [
    {"id": 2, "measId": 900000000000002, "weight": 201.3, "bmi": 27.6, "bodyFatRate": 24.1, "fatMass": 48.5,
     "weightWithOutFat": 152.8, "muscleMass": 145.0, "skeletalMuscle": 88.0, "skeletalMuscleRate": 43.7,
     "visceralFatIndex": 9.0, "subcutaneousFat": 18.0, "bodyWater": 55.0, "boneMass": 8.8, "proteinRate": 16.0,
     "bmr": 1750, "ffmi": 19.5, "bodyAge": 38, "bodyScore": 74, "whr": 0.88, "waist": "36.0", "hip": "39.5",
     "chest": "", "macAddress": "F8:8F:C8:00:00:00", "createTimestamp": 1786644000,
     "createTime": "2026-08-13 18:00:00"},
    {"id": 1, "measId": 900000000000001, "weight": 203.5, "bodyFatRate": 26.4, "skeletalMuscle": 86.2,
     "createTimestamp": 1785434400, "createTime": "2026-07-30 18:00:00"},
]


def body_route(rows):
    def route(request):
        page, size = int(request.url.params["pageNo"]), int(request.url.params["pageSize"])
        return rows[(page - 1) * size: page * size]
    return route


def _weight(ts, weight, source_type):
    return {"weight": weight, "sourceType": source_type, "createTimestamp": ts,
            "dataCreateTime": dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")}


# The app's weight history, grouped per day, newest first: a profile re-save, a health-app import stored
# twice, the two scale readings, and a typo.
WEIGHT_GROUPS = [
    {"dateStr": "2026-08-26", "weights": [_weight(1787745600, 216.0, 3)]},                 # re-save of 216.0
    {"dateStr": "2026-08-20", "weights": [_weight(1787227200, 216.0, 6), _weight(1787245200, 216.0, 6)]},
    {"dateStr": "2026-08-16", "weights": [_weight(1786896000, 201.3, 3)]},                 # re-save of the scale's 201.3
    {"dateStr": "2026-08-13", "weights": [_weight(1786644000, 201.3, 1)]},
    {"dateStr": "2026-07-30", "weights": [_weight(1785434400, 203.5, 1), _weight(1785434500, 140.0, 3)]},
]


def weights_route(groups):
    def route(request):
        page, size = int(request.url.params["pageNo"]), int(request.url.params["pageSize"])
        return groups[(page - 1) * size: page * size]
    return route


def _monitor_point(day, hour, val):
    ts = int(dt.datetime.combine(day, dt.time(hour)).timestamp())
    return {"date": "utc string", "createTimestamp": ts, "val": val}


MONITOR = {
    "restingHeartRate": {"type": 58, "extData": '{"hasBasicData":false,"missingDays":4}',
                         "trendList": [_monitor_point(TODAY - dt.timedelta(days=i), 6, v)
                                       for i, v in enumerate([68.0, 61.0, 62.0, 60.0, 61.0, 62.0, 60.0])]},
    "respiratoryRate": {"type": 61, "trendList": [_monitor_point(TODAY, 6, 14.4), _monitor_point(TODAY - dt.timedelta(days=1), 6, 14.8)]},
    "skinTemperature": {"type": 64, "trendList": [_monitor_point(TODAY, 6, 41.79)]},
    "stress": {"type": 62, "trendList": []},
    "bloodOxygen": {"type": 60, "extData": '{"upperBound":1.0,"lowerBound":0.9,"hasBasicData":false,"missingDays":0}'},
}


def load_route(request):
    start = dt.date.fromisoformat(request.url.params["startDate"])
    end = dt.date.fromisoformat(request.url.params["endDate"])
    rows, day = [], start
    while day <= end:
        load = {TODAY: 160, TODAY - dt.timedelta(days=2): 60, TODAY - dt.timedelta(days=9): 40}.get(day, 0)
        no_range = day == TODAY - dt.timedelta(days=2)          # the app sometimes gives no range (0-0)
        rows.append({"dateStr": day.isoformat(), "trainingLoadValue": load, "trainingLoadUnit": "TRIMP",
                     "trainingCount": 1 if load else 0, "recommendMin": 0 if no_range else 10,
                     "recommendMax": 0 if no_range else 120})
        day += dt.timedelta(days=1)
    return rows


def _ts(day, hour, minute=0):
    return int(dt.datetime.combine(day, dt.time(hour, minute)).timestamp())


# Nights by the date they ended on: TODAY and the day before have sleep; TODAY-2 has a readiness value
# only. HRV came through once. Every other day is empty.
def _night(day, score, asleep_s, bed, wake, stages, parts, text):
    return {"sleep": float(asleep_s), "bedDownSleep": asleep_s + 1200, "startTimeStamp": _ts(day - dt.timedelta(days=1), *bed)
            if bed[0] > 12 else _ts(day, *bed), "endTimeStamp": _ts(day, *wake), "sleepScore": score,
            "dtos": [{"sleepType": 7, "sleep": 0.0}, {"sleepType": 6, "sleep": 0.0}]
            + [{"sleepType": t, "sleep": float(v)} for t, v in stages.items()]
            + [{"sleepType": 1, "sleep": float(asleep_s), "sleepScore": score}],
            "dataExt": "{}", **parts, "sourceType": 6, "targetSleepMin": 450, "shortText": text,
            "secondaryMetric": {"deepSleepDuration": stages[5]}}


SLEEP = {
    TODAY: _night(TODAY, 88, 27000, (22, 50), (6, 40), {2: 1200, 3: 6000, 4: 15000, 5: 6000},
                  {"sleepDurationScore": 42, "sleepQualityScore": 27, "sleepRegularityScore": 19}, "A solid night."),
    TODAY - dt.timedelta(days=1): _night(TODAY - dt.timedelta(days=1), 64, 19800, (0, 30), (6, 30),
                                         {2: 1800, 3: 3600, 4: 12600, 5: 3600},
                                         {"sleepDurationScore": 25, "sleepQualityScore": 20,
                                          "sleepEfficiencyScore": 7, "sleepRegularityScore": 12}, "Too short."),
}
NIGHT = {TODAY: {"nightRestingHeartRateResp": {"nightRestHeartRate": 68.0, "nightRestHeartRateAvg": 62.0},
                 "sleepResp": {"sleepScore": 88.0, "sleepScoreAvg": 80.0}, "nightHrvResp": {},
                 "recoveryScoreResp": {}, "muscleLoadResp": {}},
         TODAY - dt.timedelta(days=1): {"nightRestingHeartRateResp": {"nightRestHeartRate": 61.0},
                                        "nightHrvResp": {"nightHrv": 32.5, "nightHrvAvg": 32.5},
                                        "recoveryScoreResp": {"recoveryScore": 55.0, "sourceType": 6}}}
CONDITION = {TODAY - dt.timedelta(days=d): {"physicalConditionResp": {"dateStr": (TODAY - dt.timedelta(days=d)).isoformat(),
                                                                      "physicalConditionScore": s, "fitness": 100.0,
                                                                      "fatigue": f, "trainingStatus": 0.6}}
             for d, s, f in ((1, 61.5, 70.0), (2, 58.0, 66.0))}


def by_day_route(table, empty):
    def route(request):
        day = dt.date.fromisoformat(request.url.params["dateStr"])
        return table.get(day, empty() if callable(empty) else empty)
    return route


def condition_route(request):
    day = dt.date.fromisoformat(request.url.params["dateStr"])
    if day in CONDITION:
        return CONDITION[day]
    return httpx2.Response(200, json={"code": 500, "message": "server error"})


def standard_routes() -> dict:
    routes = {
        ("GET", "/api/app/userinfo/info"): PROFILE,
        ("GET", HISTORY_PATH): history_route(HISTORY),
        ("GET", DETAIL + "cttTrainingInfoDetail/5001"): CTT_5001,
        ("GET", DETAIL + "cttTrainingInfoDetail/5000"): CTT_5000,
        ("GET", DETAIL + "cttTrainingInfo/5001"): SUMMARY_5001,
        ("GET", DETAIL + "freeTraining/6001"): FREE_6001,
        ("GET", DETAIL + "freeTraining/6002"): QUICK_6002,
        ("GET", DETAIL + "freeTrainingDetail/6002"): QUICK_6002_DETAIL,
        ("GET", DETAIL + "courseTrainingInfoDetail/7001"): [],
        ("GET", DETAIL + "courseTrainingInfo/7001"): ROWING_SUMMARY_7001,
        ("GET", "/api/app/boatingSkiDataGraph/row-uuid-7001"): ROWING_GRAPH_7001,
        ("GET", DETAIL + "courseTrainingInfoDetail/7004"): [],
        ("GET", DETAIL + "courseTrainingInfo/7004"): ROWING_SUMMARY_7004,
        ("GET", "/api/app/boatingSkiDataGraph/row-uuid-7004"): {"pointDataList": []},
        ("GET", DETAIL + "freeTraining/7002"): AEROBIC_7002,
        ("GET", DETAIL + "freeTrainingDetail/7002"): AEROBIC_INTERVALS,
        ("GET", "/api/app/watchMsg/getHeartRateGraph"): HEART_RATE,
        ("GET", "/api/mobile/v2/report/userTrainingDataStat"): RANGE_STAT,
        ("GET", "/api/app/v5/trainingCalendar/monthNew"): CALENDAR_2026_08,
        ("GET", "/api/app/actionLibraryTab/list"): TABS,
        ("GET", "/api/app/actionLibraryGroup/trainingPartGroup"):
            lambda req: GROUPS_BY_TAB.get(int(req.url.params["tabId"]), []),
        ("GET", "/api/app/actionLibraryGroup/list"): batch_route(LIBRARY),
        ("GET", STATS_PATH): stats_route(STATS),
        ("GET", "/api/app/accessories/list"): ACCESSORIES,
        ("GET", TEMPLATES_PATH): TEMPLATES,
        ("GET", TEMPLATE_DETAIL_PATH):
            lambda req: TEMPLATE_9001 if req.url.params.get("code") == "a" * 24 else None,
        ("POST", RESERVE_PATH): True,
        ("GET", BODY_PATH): body_route(BODY_READINGS),
        ("GET", WEIGHTS_PATH): weights_route(WEIGHT_GROUPS),
        ("GET", MONITOR_PATH): MONITOR,
        ("GET", LOAD_PATH): load_route,
        ("GET", SLEEP_PATH): by_day_route(SLEEP, {"sleep": 0, "targetSleepMin": 450}),
        ("GET", NIGHT_PATH): by_day_route(NIGHT, lambda: {"recoveryScoreResp": {}, "nightHrvResp": {}, "nightRestingHeartRateResp": {}, "sleepResp": {}, "muscleLoadResp": {}}),
        ("GET", CONDITION_PATH): condition_route,
        ("GET", "/api/mobile/exclusivePlan/page"): PROGRAMS,
        ("GET", "/api/app/exclusivePlan/77"): PROGRAM_77,
    }
    for item in LIBRARY:
        routes[("GET", f"/api/app/actionLibraryGroup/{item['id']}")] = item
    return copy.deepcopy(routes)
