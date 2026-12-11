"""Helpers shared by the tool modules."""

from __future__ import annotations

import datetime as dt

from mcp.server.mcpserver.exceptions import ToolError

from ..speediance.client import Rejected
from ..library import accessory_names, resolve_exercise, summarize_exercise
from ..speediance.parsing import is_cardio, normalize_session, parse_list_exercises
from ..speediance.routes import FREE_ROUTE


def parse_date(value, field: str = "date") -> str:
    try:
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError
        return dt.date.fromisoformat(value).isoformat()
    except ValueError:
        raise ToolError(f"{field} must be a real date in YYYY-MM-DD form, got {value!r}.") from None


def parse_month(value) -> tuple[str, str, str]:
    try:
        if not isinstance(value, str) or len(value) != 7:
            raise ValueError
        year, month = value.split("-")
        first = dt.date(int(year), int(month), 1)
    except ValueError:
        raise ToolError(f"month must be YYYY-MM, got {value!r}.") from None
    following = dt.date(first.year + first.month // 12, first.month % 12 + 1, 1)
    return value, first.isoformat(), (following - dt.timedelta(days=1)).isoformat()


def is_health_import(record: dict) -> bool:
    """Walks and rides synced from a phone health app — not machine sessions."""
    return not record.get("trainingId") or bool(record.get("belongUserHealth"))


TEMPLATE_DELETED = "100041"
TEMPLATE_DELETED_NOTE = ("The template this session was trained from has since been deleted, and Speediance no "
                         "longer serves its per-exercise detail. The history totals still stand.")


def is_template_deleted(exc: BaseException) -> bool:
    """Speediance's code 100041: a session whose template was deleted can't be read any more. It's
    permanent for that session, so aggregate tools skip it instead of failing as a whole."""
    return isinstance(exc, Rejected) and str(exc.code) == TEMPLATE_DELETED


def session_exercises(app, route: str, payload, training_id) -> dict:
    """Parse a session's exercises, falling back to freeTrainingDetail for a quick single-exercise
    session: `freeTraining` on a type-7/1/6 session sometimes has no `actionList` at all (a strength
    session logged as one movement), while `freeTrainingDetail` still has the real per-set data in
    the same list-route shape as custom-template/course sessions. Guided cardio already gets its
    data from the separate `intervals` route, so this never fires for it."""
    parsed = normalize_session(route, payload)
    if (route == FREE_ROUTE and isinstance(payload, dict) and not parsed["exercises"]
            and not is_cardio(payload)):
        rows = app.api.free_intervals(training_id)
        if rows:
            parsed = {**parsed, "exercises": parse_list_exercises(rows)}
    return parsed


def _health_time(record: dict, which: str) -> dt.datetime | None:
    """A phone-health import's start or end as local time. Its startTime/endTime strings are UTC (unlike
    machine sessions'), so the epoch-seconds timestamp is used, or the string read as UTC without one."""
    ts = record.get(f"{which}Timestamp")
    if isinstance(ts, (int, float)) and ts > 0:
        return dt.datetime.fromtimestamp(ts)
    try:
        utc = dt.datetime.strptime(str(record.get(f"{which}Time")), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return utc.replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None)


def _health_window(record: dict) -> tuple[dt.datetime | None, dt.datetime | None]:
    start, end = _health_time(record, "start"), _health_time(record, "end")
    seconds = record.get("trainingTime") or 0
    if start and not end and seconds:
        end = start + dt.timedelta(seconds=seconds)
    if end and not start and seconds:
        start = end - dt.timedelta(seconds=seconds)
    return start, end


def _miles(record: dict) -> float:
    try:
        return float(record.get("mileage") or 0)
    except (TypeError, ValueError):
        return 0.0


def merge_health_imports(records: list) -> list[dict]:
    """Phone-health imports (walks, rides...) as small summaries, one per activity. Not gym sessions.

    The phone's health store often holds the same walk twice, written by two apps (e.g. a walking pad's
    app and the phone or watch), sometimes with one of them split into pieces. Speediance imports every
    copy. Times are local (the records' own time strings are UTC). Records whose time windows overlap are merged into one activity spanning them all: minutes is
    that span, calories the largest single value (copies, not extra work). The copies' distances
    often disagree; then distanceMiles is left out and distances lists each copy's value. `records`
    says how many imports were merged."""
    timed, untimed = [], []
    for record in records:
        start, end = _health_window(record)
        (timed if start and end else untimed).append((start, end, record))
    clusters: list[list] = []
    for start, end, record in sorted(timed, key=lambda x: x[0]):
        if clusters and start < clusters[-1][1]:
            cluster = clusters[-1]
            cluster[1] = max(cluster[1], end)
            cluster[2].append(record)
        else:
            clusters.append([start, end, [record]])
    out = []
    for start, end, group in clusters:
        out.append(_activity(group, start, end))
    for _, _, record in untimed:
        out.append(_activity([record], None, None))
    return out


def _activity(group: list, start: dt.datetime | None, end: dt.datetime | None) -> dict:
    titles = [r.get("title") for r in group if r.get("title")]
    if start and end:
        minutes = round((end - start).total_seconds() / 60)
    else:
        minutes = round(max(r.get("trainingTime") or 0 for r in group) / 60)
    calories = [r.get("calorie") for r in group if r.get("calorie") is not None]
    out = {"title": titles[0] if titles else "Phone health app activity", "minutes": minutes,
           "calorie": max(calories) if calories else None, "source": "phone health app"}
    if start:
        out["date"], out["start"] = start.date().isoformat(), start.strftime("%H:%M")
        out["end"] = end.strftime("%H:%M")
    else:
        out["date"] = str(group[0].get("startTime") or group[0].get("endTime") or "")[:10]  # no usable time
    miles = [round(m, 2) for m in (_miles(r) for r in group) if m >= 0.01]
    if miles and max(miles) - min(miles) <= 0.1 * max(miles):
        out["distanceMiles"] = max(miles)
    elif miles:
        out["distances"] = sorted(miles)
    if len(group) > 1:
        out["records"] = len(group)
    return out


def record_summary(record: dict | None) -> dict | None:
    if not record:
        return None
    return {"trainingId": record.get("trainingId"), "type": record.get("type"), "title": record.get("title"),
            "date": str(record.get("startTime", ""))[:10],
            "minutes": round((record.get("trainingTime") or 0) / 60),
            "calorie": record.get("calorie"), "volume": record.get("totalCapacity")}


class AmbiguousExercise(ToolError):
    def __init__(self, name: str, matches: list[dict]):
        self.matches = [{"groupId": m["groupId"], "name": m["name"],
                         "muscle": (m["muscles"] or [None])[0], "equipment": m["equipment"]} for m in matches]
        listing = "; ".join(f"{m['name']} (group_id {m['groupId']})" for m in self.matches)
        super().__init__(f"'{name}' matches several exercises: {listing}. Call again with the group_id you mean.")


def library_items(app) -> list[dict]:
    names = accessory_names(app.api.accessories())
    return [summarize_exercise(raw, names) for raw in app.api.library()]


def resolve_group(app, exercise: str = "", group_id: int = 0) -> dict:
    items = library_items(app)
    if group_id:
        for item in items:
            if item["groupId"] == int(group_id):
                return item
        raise ToolError(f"No exercise with group_id {group_id} in the library.")
    if not str(exercise or "").strip():
        raise ToolError("Give an exercise name or a group_id.")
    item, candidates = resolve_exercise(items, exercise)
    if item:
        return item
    if candidates:
        raise AmbiguousExercise(exercise, candidates)
    raise ToolError(f"No exercise matches '{exercise}'. Try list_exercises with a shorter query.")
