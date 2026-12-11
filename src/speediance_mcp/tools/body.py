"""Speediance Smart Scale readings (body composition), read from the app's own history list.

Weights (weight, fat/lean/muscle/bone mass) are in the account's displayUnit, like everything else.
Waist and other girths are as the scale reports them (inches on an lb account). The reading's
createTime is UTC, so dates and times here come from createTimestamp in local time."""

from __future__ import annotations

import datetime as dt

from ..speediance.client import SpeedianceError

STALE_DAYS = 14

# (output key, Speediance field)
_FIELDS = (
    ("weight", "weight"), ("bmi", "bmi"), ("bodyFatPct", "bodyFatRate"), ("fatMass", "fatMass"),
    ("leanMass", "weightWithOutFat"), ("muscleMass", "muscleMass"), ("skeletalMuscle", "skeletalMuscle"),
    ("skeletalMusclePct", "skeletalMuscleRate"), ("visceralFat", "visceralFatIndex"),
    ("subcutaneousFatPct", "subcutaneousFat"), ("bodyWaterPct", "bodyWater"), ("boneMass", "boneMass"),
    ("proteinPct", "proteinRate"), ("bmr", "bmr"), ("ffmi", "ffmi"), ("bodyAge", "bodyAge"),
    ("bodyScore", "bodyScore"), ("whr", "whr"),
)
_GIRTHS = ("waist", "hip", "chest", "neck", "upperArm", "thigh")


def _number(value):
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def measured_at(raw: dict) -> dt.datetime | None:
    ts = raw.get("createTimestamp")
    if isinstance(ts, (int, float)) and ts > 0:
        return dt.datetime.fromtimestamp(ts)
    text = raw.get("createTime")
    if text:      # UTC on the wire
        try:
            utc = dt.datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc)
            return utc.astimezone().replace(tzinfo=None)
        except ValueError:
            return None
    return None


def reading(raw: dict) -> dict:
    """One scale reading in plain names. `id` is the scale's measurement id (stable across reads)."""
    when = measured_at(raw)
    out = {"id": str(raw.get("measId") or raw.get("id") or raw.get("uuid") or ""),
           "date": when.date().isoformat() if when else None,
           "time": when.strftime("%H:%M") if when else None}
    for key, field in _FIELDS:
        out[key] = _number(raw.get(field))
    girths = {g: _number(raw.get(g)) for g in _GIRTHS}
    out["girths"] = {g: v for g, v in girths.items() if v is not None}
    return out


def readings(app) -> list[dict]:
    """All readings, newest first."""
    rows = [reading(r) for r in app.api.body_measurements()]
    return sorted((r for r in rows if r["date"]), key=lambda r: (r["date"], r["time"] or ""), reverse=True)


def latest_weigh_in(app) -> dict | None:
    """{date, weight, daysOld, stale} for the newest reading, or None (no scale data or unreadable)."""
    try:
        rows = readings(app)
    except SpeedianceError:
        return None
    if not rows:
        return None
    days = (app.api.today() - dt.date.fromisoformat(rows[0]["date"])).days
    return {"date": rows[0]["date"], "weight": rows[0]["weight"], "daysOld": days, "stale": days > STALE_DAYS}


def get_body_composition(app, limit: int = 12) -> dict:
    """Speediance Smart Scale history, newest first: weight, body fat %, fat and lean mass, skeletal
    muscle, visceral fat, BMR, body water, bone mass, protein, FFMI, body age/score, and waist and other
    girths. Masses are in displayUnit. `daysSinceLast` and `stale` (more than 14 days) say how current the
    bodyweight is — the profile's bodyweight is simply the last reading, however old. When stale, say so
    and suggest a weigh-in rather than treating the number as today's. Trend over weeks, not single
    readings: scale body-fat estimates move with hydration."""
    limit = max(1, min(int(limit), 200))
    rows = readings(app)
    latest = rows[0] if rows else None
    days = (app.api.today() - dt.date.fromisoformat(latest["date"])).days if latest else None
    return {
        "displayUnit": app.api.unit,
        "count": len(rows),
        "latest": latest,
        "daysSinceLast": days,
        "stale": days is None or days > STALE_DAYS,
        "readings": rows[:limit],
    }
