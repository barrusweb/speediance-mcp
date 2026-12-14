"""Recovery signals: the app's health monitor (daily resting HR, respiratory rate, skin temperature,
stress, blood oxygen from the wearable it imports) and its daily training load (TRIMP) with the
recommended range. The monitor only returns about the last 7 days; training load goes back further.
Monitor dates come from createTimestamp in local time (its `date` string is UTC). `night` reads one
night's sleep, overnight HRV and the app's readiness score (one day per request, three requests)."""

from __future__ import annotations

import datetime as dt
import json
from statistics import mean

from ..speediance.client import Rejected, SpeedianceError
from .. import localtime
from .body import measured_at

# monitor key -> (output name, unit)
MONITOR = {
    "restingHeartRate": ("restingHeartRate", "bpm"),
    "respiratoryRate": ("respiratoryRate", "breaths/min"),
    "skinTemperature": ("skinTemperature", "device value; compare day to day only"),
    "stress": ("stress", "app score"),
    "bloodOxygen": ("bloodOxygen", "fraction"),
}
MAX_DAYS = 120


def monitor_days(app) -> tuple[list[dict], dict]:
    """([{date, time, metric, value}], {metric: {missingDays, hasBaseline}}) from the health monitor."""
    raw = app.api.health_monitor()
    values, status = [], {}
    for key, (name, _unit) in MONITOR.items():
        block = raw.get(key) or {}
        try:
            ext = json.loads(block.get("extData") or "{}")
        except ValueError:
            ext = {}
        if ext:
            status[name] = {"hasBaseline": bool(ext.get("hasBasicData")), "missingDays": ext.get("missingDays")}
        for point in block.get("trendList") or []:
            when = measured_at({"createTimestamp": point.get("createTimestamp"), "createTime": point.get("date")})
            if when is None or point.get("val") is None:
                continue
            values.append({"date": when.date().isoformat(), "time": when.strftime("%H:%M"), "metric": name,
                           "value": float(point["val"])})
    return values, status


def load_days(app, start: dt.date, end: dt.date) -> list[dict]:
    """[{date, load, rangeMin, rangeMax, sessions}] per day, start..end."""
    out = []
    for r in app.api.training_load(start, end):
        if not r.get("dateStr"):
            continue
        out.append({"date": r["dateStr"], "load": r.get("trainingLoadValue") or 0,
                    "rangeMin": r.get("recommendMin"), "rangeMax": r.get("recommendMax"),
                    "sessions": r.get("trainingCount") or 0})
    return out


# sleepType in the sleep answer's dtos -> stage name (1 is the whole night; 6 and 7 have only been 0)
SLEEP_STAGES = {2: "awake", 3: "rem", 4: "light", 5: "deep"}
SCORE_PARTS = {"duration": "sleepDurationScore", "quality": "sleepQualityScore",
               "regularity": "sleepRegularityScore", "efficiency": "sleepEfficiencyScore"}


def _minutes(seconds) -> int | None:
    return round(seconds / 60) if isinstance(seconds, (int, float)) else None


def _clock(ts) -> str | None:
    """Epoch seconds -> local 'YYYY-MM-DDTHH:MM'."""
    if not isinstance(ts, (int, float)) or ts <= 0:
        return None
    return localtime.from_timestamp(ts).strftime("%Y-%m-%dT%H:%M")


def _sleep(raw: dict) -> dict | None:
    if not raw.get("sleep") or not raw.get("sleepScore"):
        return None
    stages = {SLEEP_STAGES[d["sleepType"]]: _minutes(d.get("sleep"))
              for d in raw.get("dtos") or [] if d.get("sleepType") in SLEEP_STAGES}
    parts = {name: raw[key] for name, key in SCORE_PARTS.items() if raw.get(key) is not None}
    return {"score": raw["sleepScore"], "asleepMinutes": _minutes(raw["sleep"]),
            "inBedMinutes": _minutes(raw.get("bedDownSleep")), "bedtime": _clock(raw.get("startTimeStamp")),
            "wake": _clock(raw.get("endTimeStamp")), "stageMinutes": stages, "scoreParts": parts,
            "goalMinutes": raw.get("targetSleepMin"), "comment": raw.get("shortText") or None}


def night(app, day: dt.date) -> dict:
    """The night that ended on local date `day`: `sleep` (score 0-100 and its parts, minutes asleep, in bed
    and per stage, local bed and wake times, the user's goal, the app's comment), `hrv` (ms) and the app's
    `recoveryScore` when the wearable sent them, and `condition`: the app's readiness model (score 0-100,
    fitness, fatigue, trainingStatus). Missing parts are None. Auth and network errors are raised."""
    sleep = _sleep(app.api.sleep_night(day))
    rec = app.api.night_recovery(day)
    hrv = (rec.get("nightHrvResp") or {}).get("nightHrv")
    score = (rec.get("recoveryScoreResp") or {}).get("recoveryScore")
    try:
        cond_raw = app.api.physical_condition(day)
    except Rejected as exc:
        if exc.code != 500:   # 500 is the server's answer for a day without a value
            raise
        cond_raw = {}
    pc = cond_raw.get("physicalConditionResp") or {}
    condition = None
    if pc.get("physicalConditionScore") is not None:
        condition = {"score": pc["physicalConditionScore"], "fitness": pc.get("fitness"),
                     "fatigue": pc.get("fatigue"), "trainingStatus": pc.get("trainingStatus")}
    return {"date": day.isoformat(), "sleep": sleep, "hrv": hrv, "recoveryScore": score, "condition": condition}


def _trend(points: list[dict]) -> dict | None:
    if not points:
        return None
    points = sorted(points, key=lambda p: p["date"])
    latest = points[-1]
    avg = round(mean(p["value"] for p in points), 1)
    return {"latest": latest["value"], "latestDate": latest["date"], "average": avg,
            "vsAverage": round(latest["value"] - avg, 1), "days": len(points)}


def get_recovery(app, days: int = 14) -> dict:
    """Recovery signals for autoregulating training. `daily` has, per day (newest first): resting heart
    rate (bpm), respiratory rate, stress, skin temperature (device value, only meaningful day to day) from
    the wearable the Speediance app imports (monitor values cover about the last 7 days), and the app's
    training load (TRIMP) with its recommended range for that day (0-0 means no recommendation). `restingHeartRate` and
    `respiratoryRate` summarize the monitor days: latest vs their average. A resting HR well above its
    average (about 5+ bpm), or several days of load above the recommended range, are reasons to hold or
    lighten a session; one odd day is noise. `baseline` says whether the app has enough days to judge
    (missingDays still to go)."""
    days = max(1, min(int(days), MAX_DAYS))
    today = app.api.today()
    start = today - dt.timedelta(days=days - 1)
    try:
        monitor, status = monitor_days(app)
    except SpeedianceError:
        monitor, status = [], {}
    try:
        loads = load_days(app, start, today)
    except SpeedianceError:
        loads = []
    by_day: dict[str, dict] = {}
    for p in monitor:
        if p["date"] >= start.isoformat():
            by_day.setdefault(p["date"], {"date": p["date"]})[p["metric"]] = p["value"]
    for row in loads:
        by_day.setdefault(row["date"], {"date": row["date"]}).update(
            {"trainingLoad": row["load"], "loadRangeMin": row["rangeMin"], "loadRangeMax": row["rangeMax"],
             "sessions": row["sessions"]})
    week = [r for r in loads if r["date"] > (today - dt.timedelta(days=7)).isoformat()]
    # a 0-0 range is the app having no recommendation that day, not "rest"
    over = [r["date"] for r in loads if r["rangeMax"] and r["load"] > r["rangeMax"]]
    return {
        "windowDays": days,
        "units": {name: unit for name, unit in MONITOR.values()} | {"trainingLoad": "TRIMP"},
        "restingHeartRate": _trend([p for p in monitor if p["metric"] == "restingHeartRate"]),
        "respiratoryRate": _trend([p for p in monitor if p["metric"] == "respiratoryRate"]),
        "trainingLoad": {"last7Days": sum(r["load"] for r in week), "sessionsLast7Days": sum(r["sessions"] for r in week),
                         "daysAboveRange": over},
        "baseline": status,
        "daily": [by_day[k] for k in sorted(by_day, reverse=True)],
    }


def summary(app) -> dict | None:
    """A compact recovery line for the athlete snapshot, or None when nothing can be read."""
    try:
        got = get_recovery(app, days=7)
    except SpeedianceError:
        return None
    if not got["restingHeartRate"] and not got["trainingLoad"]["last7Days"]:
        return None
    return {"restingHeartRate": got["restingHeartRate"], "trainingLoad": got["trainingLoad"]}
