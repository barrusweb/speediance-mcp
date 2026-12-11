"""Speediance Smart Scale readings (body composition), read from the app's own history list.

Bodyweight entries from every source come from the app's weight history (weight_entries).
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


# weightGroupByDate sourceType -> where the entry came from
WEIGHT_SOURCES = {1: "scale", 3: "entered in app", 6: "health app"}
OUTLIER = 0.2          # an entry more than 20% from the median of all entries is a typo


def weight_entries(app) -> list[dict]:
    """Every bodyweight entry from any source, newest first, cleaned up:
    - the same weight twice on one day (one import, two copies) is kept once;
    - an entry more than 20% from the median of all entries is dropped as a typo;
    - an entry typed in the app with exactly the weight of an earlier entry is marked `resave`: saving the
      profile re-posts the weight it already holds (often the last scale reading), so it is not a new
      weigh-in."""
    rows = []
    for raw in app.api.weight_entries():
        weight = _number(raw.get("weight"))
        when = measured_at({"createTimestamp": raw.get("createTimestamp"), "createTime": raw.get("dataCreateTime")})
        if weight is None or when is None:
            continue
        source = WEIGHT_SOURCES.get(raw.get("sourceType"), "other")
        rows.append({"date": when.date().isoformat(), "time": when.strftime("%H:%M"), "weight": weight,
                     "source": source})
    if not rows:
        return []
    ordered = sorted(w["weight"] for w in rows)
    median = ordered[len(ordered) // 2]
    rows = [r for r in rows if abs(r["weight"] - median) <= OUTLIER * median]
    rows.sort(key=lambda r: (r["date"], r["time"]))
    out: list[dict] = []
    for r in rows:
        if out and out[-1]["date"] == r["date"] and out[-1]["weight"] == r["weight"]:
            continue
        r["resave"] = r["source"] == "entered in app" and any(o["weight"] == r["weight"] for o in out)
        out.append(r)
    return out[::-1]


def _weigh_in(entry: dict, today: dt.date) -> dict:
    days = (today - dt.date.fromisoformat(entry["date"])).days
    return {"date": entry["date"], "weight": entry["weight"], "source": entry.get("source", "scale"),
            "daysOld": days, "stale": days > STALE_DAYS}


def latest_weigh_in(app) -> dict | None:
    """{date, weight, source, daysOld, stale} for the newest real weigh-in from any source (a profile
    re-save doesn't count), or None when there is none or it can't be read."""
    try:
        entries = [e for e in weight_entries(app) if not e["resave"]]
    except SpeedianceError:
        entries = []
    if not entries:
        try:
            entries = readings(app)
        except SpeedianceError:
            return None
    return _weigh_in(entries[0], app.api.today()) if entries else None


def get_body_composition(app, limit: int = 12) -> dict:
    """Bodyweight and Speediance Smart Scale history, newest first. `lastWeighIn` is the newest real
    weigh-in from any source (scale, typed in the app, or a health-app import) with `daysOld` and `stale`
    (more than 14 days): the profile's bodyweight is simply the last value saved, however old, so when
    stale say so and suggest a weigh-in rather than treating it as today's. `weights` lists every bodyweight
    entry with its source (typos and duplicate copies removed; `resave` marks a profile save that repeated
    the last weight). `readings` are full scale readings: body fat %, fat and lean mass, skeletal muscle,
    visceral fat, BMR, body water, bone mass, protein, FFMI, body age/score, waist and other girths.
    Masses are in displayUnit. Trend over weeks, not single readings: scale body-fat estimates move with
    hydration."""
    limit = max(1, min(int(limit), 200))
    rows = readings(app)
    try:
        weights = weight_entries(app)
    except SpeedianceError:
        weights = []
    real = [w for w in weights if not w["resave"]] or rows
    last = _weigh_in(real[0], app.api.today()) if real else None
    return {
        "displayUnit": app.api.unit,
        "lastWeighIn": last,
        "weights": weights[:limit],
        "count": len(rows),
        "readings": rows[:limit],
    }
