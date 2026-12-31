"""Build, read back and verify custom-template bodies (spec §8.3). Pure.

Write-fault rules: totalCapacity is never null; templatePresetId and totalCapacity depend on the
account unit (lb: -1 and the raw sum — verified live; kg: 1 and x2.2 — per pookey/speediance-cli);
unilateral movements auto-alternate sides; counterweight2 is always empty; every write is verified
by reading the template back.
"""

from __future__ import annotations

import math

KG_LB_SCALE = 2.2
MAX_WEIGHT = 1000.0

# Dynamic Weight modes, stored per set in `sportMode`. 1 standard and 3 eccentric are agreed by
# pookey/speediance-cli and hbui3/UnofficialSpeedianceWorkoutManager; hbui3 also has 2 = chains, which
# pookey calls unverified. Chains is accepted so a stored chains set survives an edit unchanged.
SPORT_MODES = {"standard": 1, "chains": 2, "eccentric": 3}
SPORT_MODE_NAMES = {1: "standard", 2: "chains", 3: "eccentric"}


def _int(value, default=0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _csv(value) -> list[str]:
    text = str(value or "").strip()
    return [part.strip() for part in text.split(",")] if text else []


def _weight(raw: dict, number: int) -> float:
    """A reps set's weight: int/float or a plain numeric string, finite, 0-1000, at most one
    decimal place. Anything else — missing, a bool, "50 lb", NaN, inf, too many decimals — is a
    ValueError rather than a silent coercion to 0 or a silently rounded value."""
    value = raw.get("weight")
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"set {number}: weight must be a number")
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"set {number}: weight must be a number") from None
    if not math.isfinite(value):
        raise ValueError(f"set {number}: weight must be a number")
    if value < 0 or value > MAX_WEIGHT:
        raise ValueError(f"set {number}: weight must be 0-{MAX_WEIGHT:g}")
    if abs(value * 10 - round(value * 10)) > 1e-9:
        raise ValueError(f"set {number}: weights have at most one decimal place")
    return value


def _whole(raw: dict, key: str, number: int) -> int:
    """A whole-number field (reps, seconds, level): an int, an integral float or a numeric string.
    Bools and fractional values (8.9 reps) are a ValueError, never truncated. Missing -> 0."""
    value = raw.get(key)
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"set {number}: {key} must be a whole number")
    try:
        as_float = float(value)
    except ValueError:
        raise ValueError(f"set {number}: {key} must be a whole number") from None
    if not math.isfinite(as_float) or as_float != int(as_float):
        raise ValueError(f"set {number}: {key} must be a whole number")
    return int(as_float)


_SIDE_WORDS = {"left": 1, "l": 1, "right": 2, "r": 2, "none": 0, "both": 0}


def _set_side(raw: dict, number: int) -> int | None:
    """None/0 (no side), or 1 (left) / 2 (right) as an int; "left"/"right" are accepted too."""
    value = raw.get("side")
    error = ValueError(f"set {number}: side must be 1 (left) or 2 (right)")
    if value is None:
        return None
    if isinstance(value, str) and value.strip().lower() in _SIDE_WORDS:
        return _SIDE_WORDS[value.strip().lower()] or None
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise error
    try:
        as_float = float(value)
    except ValueError:
        raise error from None
    if as_float not in (0, 1, 2):
        raise error
    return int(as_float) or None


def _set_mode(raw: dict, kind: str, number: int) -> int | None:
    """Optional Dynamic Weight mode for a set: "standard" or "eccentric" (or 1 / 3). None = not given."""
    value = raw.get("mode")
    if value is None or value == "":
        return None
    if isinstance(value, str) and value.strip().lower() in SPORT_MODES:
        mode = SPORT_MODES[value.strip().lower()]
    elif not isinstance(value, bool) and isinstance(value, int) and value in SPORT_MODES.values():
        mode = value
    else:
        raise ValueError(f"set {number}: mode must be one of {', '.join(SPORT_MODES)}")
    if kind != "reps" and mode != SPORT_MODES["standard"]:
        raise ValueError(f"set {number}: only weighted reps sets can use {SPORT_MODE_NAMES[mode]} mode")
    return mode


def _with_mode(set_: dict, mode) -> dict:
    """Add "mode" only when there is one, so sets without Dynamic Weight look exactly as before."""
    if mode is not None:
        set_["mode"] = mode
    return set_


def validate_sets(kind: str, sets, default_rest: int = 60) -> list[dict]:
    if not isinstance(sets, list) or not sets:
        raise ValueError("needs at least one set")
    if len(sets) > 20:
        raise ValueError("at most 20 sets per exercise")
    out = []
    for number, raw in enumerate(sets, 1):
        if not isinstance(raw, dict):
            raise ValueError(f"set {number} must be an object")
        side = _set_side(raw, number)
        rest = _int(raw.get("rest", raw.get("rest_seconds", default_rest)), default_rest)
        if not 0 <= rest <= 600:
            raise ValueError(f"set {number}: rest must be 0-600 seconds")
        if kind == "reps" and raw.get("seconds") is not None and raw.get("reps") is None:
            # A weighted movement held for time (the app's "timed" switch): the machine holds the weight for
            # the seconds given and counts no reps.
            seconds = _whole(raw, "seconds", number)
            if not 1 <= seconds <= 3600:
                raise ValueError(f"set {number}: seconds must be 1-3600")
            mode = _set_mode(raw, kind, number)
            if mode not in (None, SPORT_MODES["standard"]):
                raise ValueError(f"set {number}: a timed set can't use {SPORT_MODE_NAMES[mode]} mode")
            out.append({"seconds": seconds, "weight": _weight(raw, number), "side": side, "rest": rest})
        elif kind == "reps":
            reps = _whole(raw, "reps", number)
            weight = _weight(raw, number)
            if not 1 <= reps <= 100:
                raise ValueError(f"set {number}: reps must be 1-100")
            out.append(_with_mode({"reps": reps, "weight": weight, "side": side, "rest": rest},
                                  _set_mode(raw, kind, number)))
        else:
            seconds = _whole(raw, "seconds", number)
            if not 1 <= seconds <= 3600:
                raise ValueError(f"set {number}: this movement is timed, so give seconds (1-3600)")
            level = None
            if kind == "level":
                level = _whole(raw, "level", number)
                if level < 1:
                    raise ValueError(f"set {number}: Vita movements need a level of 1 or more")
            out.append(_with_mode({"seconds": seconds, "level": level, "side": side, "rest": rest},
                                  _set_mode(raw, kind, number)))
    if kind == "reps" and 0 < sum("seconds" in s for s in out) < len(out):
        raise ValueError("give every set reps or every set seconds, not a mix")
    return out


def _side(spec: dict, raw: dict, index: int) -> str:
    if raw.get("side"):
        return str(raw["side"])
    if spec["unilateral"]:
        return "1" if index % 2 == 0 else "2"
    return "0"


def _stored_mode_csv(spec: dict, key: str, count: int) -> str:
    """A spec's optional stored `sportMode`/`selectCompletionMethod` CSV, when its entry count
    matches the set count; otherwise the "1" per set default."""
    values = _csv(spec.get(key))
    if len(values) == count:
        return ",".join(values)
    return ",".join("1" for _ in range(count))


TIMED_METHOD = "0"   # selectCompletionMethod for a set held for time (what the app writes for its "timed" switch)


def _select_method_csv(spec: dict) -> str:
    """Per set: "0" when a weighted movement's set is held for time, else what was stored (never a stale
    "0" on a set that now has reps) or "1"."""
    sets = spec["sets"]
    stored = _csv(spec.get("selectCompletionMethod"))
    stored = stored if len(stored) == len(sets) else ["1"] * len(sets)
    if spec["kind"] != "reps":
        return ",".join(stored)
    return ",".join(TIMED_METHOD if "seconds" in s else (m if m != TIMED_METHOD else "1")
                    for s, m in zip(sets, stored))


def _sport_mode_csv(spec: dict) -> str:
    """Per-set modes when any set names one (unnamed sets are standard); otherwise the stored CSV."""
    sets = spec["sets"]
    if any(s.get("mode") for s in sets):
        return ",".join(str(s.get("mode") or SPORT_MODES["standard"]) for s in sets)
    return _stored_mode_csv(spec, "sportMode", len(sets))


HANDLE_STEP = {"lb": 1.0, "kg": 0.5}   # the smallest per-handle step: whole pounds, half kilos


def handle_weight(total: float, unit: str) -> float:
    """One handle's weight for a dual-handle movement given as both handles together, rounded half up to
    the account's step (115 lb -> 58 per handle)."""
    step = HANDLE_STEP.get(unit, 1.0)
    return math.floor(total / 2 / step + 0.5) * step


def per_handle_sets(spec: dict, unit: str) -> list[dict]:
    """A spec's sets as the template stores them: on a dual-handle movement the weight is one handle's,
    half the total the caller gave (and the history records); anything else as given."""
    if not spec.get("dualHandle"):
        return spec["sets"]
    return [dict(s, weight=handle_weight(s["weight"], unit)) if s.get("weight") else s for s in spec["sets"]]


def build_template(name: str, specs: list[dict], *, unit: str, device_type: int, template_id=None) -> dict:
    """specs' weights are what the machine pulls in all: a dual-handle movement's is both handles together,
    stored per handle (per_handle_sets)."""
    preset = -1 if unit == "lb" else 1
    actions, total = [], 0.0
    for spec in specs:
        sets, kind = per_handle_sets(spec, unit), spec["kind"]
        timed = kind != "reps"
        # A weighted movement held for time keeps its weight but has no reps, so no volume.
        capacity = 0.0 if timed else sum(s["reps"] * s["weight"] for s in sets if "reps" in s)
        total += capacity
        rests = ",".join(str(s["rest"]) for s in sets)
        actions.append({
            "groupId": int(spec["groupId"]),
            "actionLibraryId": int(spec["variantId"]),
            "templatePresetId": preset,
            "setsAndReps": ",".join(str(s["seconds"] if timed or "seconds" in s else s["reps"]) for s in sets),
            "breakTime": rests,
            "breakTime2": rests,
            "sportMode": _sport_mode_csv(spec),
            "leftRight": ",".join(_side(spec, s, i) for i, s in enumerate(sets)),
            "selectCompletionMethod": _select_method_csv(spec),
            "completionMethod": ",".join(("2" if timed else "1") for _ in sets),
            "countType": ",".join(("2" if timed else "1") for _ in sets),
            "weights": ",".join(("0" if timed else f"{s['weight']:.1f}") for s in sets),
            "counterweight2": "",
            "counterweight": "",
            "level": ",".join((str(s["level"]) if kind == "level" else "0") for s in sets),
            "capacity": round(capacity, 1),
        })
    body = {"name": name, "actionLibraryList": actions,
            "totalCapacity": round(total * (KG_LB_SCALE if unit == "kg" else 1.0), 1),
            "deviceType": int(device_type), "bgColor": 0}
    if template_id is not None:
        body["id"] = int(template_id)
    return body


def read_template(detail: dict) -> dict:
    actions = sorted((detail or {}).get("actionLibraryList") or [], key=lambda a: a.get("sort") or 0)
    exercises = []
    for action in actions:
        counts, weights = _csv(action.get("setsAndReps")), _csv(action.get("weights"))
        levels, sides = _csv(action.get("level")), _csv(action.get("leftRight"))
        modes = _csv(action.get("sportMode"))
        rests = _csv(action.get("breakTime2") or action.get("breakTime"))
        methods = _csv(action.get("selectCompletionMethod"))
        sets = []
        for i, count in enumerate(counts):
            side = _int(sides[i]) if i < len(sides) else 0
            sets.append(_with_mode({"count": _int(count),
                                    "weight": _float(weights[i]) if i < len(weights) else None,
                                    "level": _int(levels[i]) if i < len(levels) else 0,
                                    "side": side if side in (1, 2) else None,
                                    "rest": _int(rests[i], None) if i < len(rests) else None,
                                    "timed": i < len(methods) and methods[i] == TIMED_METHOD},
                                   _int(modes[i], None) if i < len(modes) else None))
        exercises.append({"name": action.get("title") or "", "actionLibraryId": action.get("actionLibraryId"),
                          "presetId": action.get("templatePresetId"), "sets": sets,
                          "sportMode": action.get("sportMode"),
                          "selectCompletionMethod": action.get("selectCompletionMethod")})
    return {"id": detail.get("id"), "code": detail.get("code"), "name": detail.get("name"),
            "durationMinute": detail.get("durationMinute"), "exercises": exercises}


def sets_for_kind(kind: str, stored_sets: list[dict], default_rest: int = 60) -> list[dict]:
    out = []
    for s in stored_sets:
        rest = s["rest"] if s["rest"] is not None else default_rest
        if kind == "reps" and s.get("timed"):
            out.append({"seconds": s["count"], "weight": s["weight"] or 0.0, "side": s["side"], "rest": rest})
        elif kind == "reps":
            mode = s.get("mode")
            out.append(_with_mode({"reps": s["count"], "weight": s["weight"] or 0.0, "side": s["side"], "rest": rest},
                                  SPORT_MODE_NAMES.get(mode, mode) if mode is not None else None))
        else:
            out.append({"seconds": s["count"], "level": (s["level"] or None) if kind == "level" else None,
                        "side": s["side"], "rest": rest})
    return out


def verify(body: dict, stored: dict | None) -> list[str]:
    """Compare what was sent with what Speediance stored. An empty list means verified."""
    sent = body["actionLibraryList"]
    got = sorted((stored or {}).get("actionLibraryList") or [], key=lambda a: a.get("sort") or 0)
    if len(sent) != len(got):
        return [f"sent {len(sent)} exercises, Speediance stored {len(got)}"]
    problems = []
    for number, (s, g) in enumerate(zip(sent, got), 1):
        label = g.get("title") or f"exercise {number}"
        if s["actionLibraryId"] != g.get("actionLibraryId"):
            problems.append(f"{label}: exercise sent {s['actionLibraryId']} but stored {g.get('actionLibraryId')}")
        if _csv(s["setsAndReps"]) != _csv(g.get("setsAndReps")):
            problems.append(f"{label}: reps/seconds sent {s['setsAndReps']} but stored {g.get('setsAndReps')}")
        sent_w = [_float(x) or 0.0 for x in _csv(s["weights"])]
        got_w = [_float(x) or 0.0 for x in _csv(g.get("weights"))]
        if got_w or any(sent_w):
            if len(sent_w) != len(got_w) or any(abs(a - b) > 0.05 for a, b in zip(sent_w, got_w)):
                problems.append(f"{label}: weights sent {s['weights']} but stored {g.get('weights')}")
        sent_sides, got_sides = _csv(s["leftRight"]), _csv(g.get("leftRight"))
        if (got_sides or any(_int(x) for x in sent_sides)) and sent_sides != got_sides:
            problems.append(f"{label}: sides sent {s['leftRight']} but stored {g.get('leftRight')}")
        sent_levels_raw, got_levels_raw = _csv(s["level"]), _csv(g.get("level"))
        sent_levels = [_int(x) for x in sent_levels_raw]
        got_levels = [_int(x) for x in got_levels_raw]
        if (got_levels_raw or any(sent_levels)) and sent_levels != got_levels:
            problems.append(f"{label}: levels sent {s['level']} but stored {g.get('level')}")
        sent_modes, got_modes = [_int(x, 1) for x in _csv(s["sportMode"])], [_int(x, 1) for x in _csv(g.get("sportMode"))]
        if (got_modes or any(m != 1 for m in sent_modes)) and sent_modes != got_modes:
            problems.append(f"{label}: modes sent {s['sportMode']} but stored {g.get('sportMode')}")
        sent_timed = [x == TIMED_METHOD for x in _csv(s["selectCompletionMethod"])]
        got_timed = [x == TIMED_METHOD for x in _csv(g.get("selectCompletionMethod"))]
        if any(sent_timed) != any(got_timed) or (any(sent_timed) and sent_timed != got_timed):
            problems.append(f"{label}: timed sets sent {s['selectCompletionMethod']} but stored "
                            f"{g.get('selectCompletionMethod')}")
        if _csv(s["breakTime2"]) != _csv(g.get("breakTime2")):
            problems.append(f"{label}: rest sent {s['breakTime2']} but stored {g.get('breakTime2')}")
        if g.get("templatePresetId") is not None and s["templatePresetId"] != g.get("templatePresetId"):
            problems.append(f"{label}: preset sent {s['templatePresetId']} but stored {g.get('templatePresetId')}")
    return problems
