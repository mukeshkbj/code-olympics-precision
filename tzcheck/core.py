from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, available_timezones

# `from __future__ import annotations` keeps annotations such as `datetime | None` working on Python 3.9.
PAD = " \t\r\n"
TIME_RE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})[T ]([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?")
# Bare abbreviations are legacy fixed or one-region rules: "EST" never observes daylight time, but a user
# typing it in July means New York. Refuse them instead of returning a confident wrong answer.
REFUSED = {"EST", "MST", "HST", "CET", "EET", "WET", "MET", "EST5EDT", "CST6CDT", "MST7MDT", "PST8PDT", "FACTORY"}
ZONES = {name.lower(): name for name in available_timezones() if name.upper() not in REFUSED}


class InputError(ValueError):
    pass


@dataclass(frozen=True)
class Resolution:
    status: str
    local: datetime
    zone: str
    utc: tuple[datetime, ...]
    offsets: tuple[timedelta, ...]
    shift: timedelta
    next_valid: datetime | None = None


def parse_local(text: str) -> datetime:
    match = TIME_RE.fullmatch(text.strip(PAD))
    if not match:
        raise InputError(f"time must look like YYYY-MM-DD HH:MM[:SS], got {text[:40]!r}")
    try:
        return datetime(*(int(part or 0) for part in match.groups()))
    except ValueError as error:
        raise InputError(f"{text.strip(PAD)!r} is not a real date or time: {error}") from None


def find_zone(name: str) -> str:
    canonical = ZONES.get(name.strip(PAD).lower())
    if canonical is None:
        hint = "" if ZONES else " (no tz database found: run `pip install tzdata`)"
        raise InputError(f"unknown time zone {name[:40]!r}; use an IANA name such as Europe/London{hint}")
    return canonical


def resolve(text: str, zone_name: str) -> Resolution:
    return classify(parse_local(text), find_zone(zone_name))


def classify(local: datetime, key: str) -> Resolution:
    zone = ZoneInfo(key)
    readings = [local.replace(tzinfo=zone, fold=fold) for fold in (0, 1)]
    offsets = tuple(reading.utcoffset() for reading in readings)
    try:
        utcs = tuple(reading.astimezone(timezone.utc) for reading in readings)
    except OverflowError:
        raise InputError("time is too close to year 1 or 9999 to convert to UTC") from None
    # PEP 495: fold=0 reads the offset before a clock change and fold=1 the offset after it,
    # so the two readings differ exactly when the local time is skipped or repeated.
    shift = abs(offsets[0] - offsets[1])
    if shift == timedelta(0):
        return Resolution("valid", local, key, utcs[:1], offsets[:1], shift)
    # A repeated time survives a round trip through UTC on both readings; a skipped time does not.
    if all(utc.astimezone(zone).replace(tzinfo=None) == local for utc in utcs):
        return Resolution("overlap", local, key, utcs, offsets, shift)
    return Resolution("gap", local, key, (), (), shift, utcs[0].astimezone(zone))


def local_view(utc: datetime, zone_name: str) -> tuple[datetime, str | None]:
    try:
        local = utc.astimezone(ZoneInfo(zone_name))
    except OverflowError:
        raise InputError(f"attendee time in {zone_name} is outside the years 1 to 9999") from None
    twice = local.replace(fold=1 - local.fold).utcoffset() != local.utcoffset()
    return local, ("second" if local.fold else "first") if twice else None
