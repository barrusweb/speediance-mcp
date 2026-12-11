"""Local wall time for records the API gives in UTC or as epoch seconds.

ZONE is the zone local times are shown in: None means the machine's own. Tests set a fixed zone here
instead of changing the process's TZ, which only works on Unix."""

from __future__ import annotations

import datetime as dt

ZONE: dt.tzinfo | None = None


def from_utc(utc: dt.datetime) -> dt.datetime:
    """A UTC datetime (naive or aware) -> naive local wall time."""
    if utc.tzinfo is None:
        utc = utc.replace(tzinfo=dt.timezone.utc)
    return utc.astimezone(ZONE).replace(tzinfo=None)


def from_timestamp(ts: float) -> dt.datetime:
    """Epoch seconds -> naive local wall time."""
    return from_utc(dt.datetime.fromtimestamp(ts, dt.timezone.utc))
