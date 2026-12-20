from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, available_timezones

# `from __future__ import annotations` above keeps `datetime | None` working on Python 3.9.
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


def parse_local(text):
    match = TIME_RE.fullmatch(text.strip(PAD))
    if not match:
        raise InputError(f"time must look like YYYY-MM-DD HH:MM[:SS], got {text[:40]!r}")
    try:
        return datetime(*(int(part or 0) for part in match.groups()))
    except ValueError as error:
        raise InputError(f"{text.strip(PAD)!r} is not a real date or time: {error}") from None


def find_zone(name):
    canonical = ZONES.get(name.strip(PAD).lower())
    if canonical is None:
        hint = "" if ZONES else " (no tz database found: run `pip install tzdata`)"
        raise InputError(f"unknown time zone {name[:40]!r}; use an IANA name such as Europe/London{hint}")
    return canonical


def resolve(text, zone_name):
    local = parse_local(text)
    key = find_zone(zone_name)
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


def format_offset(offset):
    seconds = int(offset.total_seconds())
    sign = "+" if seconds >= 0 else "-"
    hours, rest = divmod(abs(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f"UTC{sign}{hours:02}:{minutes:02}" + (f":{secs:02}" if secs else "")


def format_utc(utc):
    return utc.isoformat().replace("+00:00", "Z")


def format_shift(shift):
    minutes = int(shift.total_seconds()) // 60
    return f"{minutes // 60}h{minutes % 60:02}m" if minutes % 60 else f"{minutes // 60}h"


def describe(result):
    head = f"{result.local.isoformat(sep=' ')} in {result.zone}"
    if result.status == "valid":
        return f"{head}: valid\n  UTC {format_utc(result.utc[0])}  ({format_offset(result.offsets[0])})"
    if result.status == "overlap":
        first, second = (f"{format_utc(u)}  ({format_offset(o)})" for u, o in zip(result.utc, result.offsets))
        return (
            f"{head}: AMBIGUOUS, repeated time (clocks go back {format_shift(result.shift)})\n"
            f"  first  occurrence: {first}\n  second occurrence: {second}"
        )
    shifted = result.next_valid
    return (
        f"{head}: DOES NOT EXIST, skipped time (clocks go forward {format_shift(result.shift)})\n"
        f"  next valid time: {shifted.replace(tzinfo=None).isoformat(sep=' ')}  "
        f"{format_utc(shifted.astimezone(timezone.utc))}  ({format_offset(shifted.utcoffset())})"
    )


def local_view(utc, zone_name):
    try:
        local = utc.astimezone(ZoneInfo(zone_name))
    except OverflowError:
        raise InputError(f"attendee time in {zone_name} is outside the years 1 to 9999") from None
    twice = local.replace(fold=1 - local.fold).utcoffset() != local.utcoffset()
    return local, ("second" if local.fold else "first") if twice else None


def views(result, attendee_zones):
    if not attendee_zones:
        return []
    instants = result.utc or (result.next_valid.astimezone(timezone.utc),)
    return [(utc, [(zone, *local_view(utc, zone)) for zone in attendee_zones]) for utc in instants]


def describe_attendees(result, attendee_zones):
    titles = {
        "valid": ["attendees"],
        "gap": ["attendees at the next valid time"],
        "overlap": ["attendees if first occurrence", "attendees if second occurrence"],
    }[result.status]
    width = max(map(len, attendee_zones))
    lines = []
    for title, (utc, rows) in zip(titles, views(result, attendee_zones)):
        lines.append(f"  {title} ({format_utc(utc)}):")
        for zone, local, repeat in rows:
            note = f"  [this local time happens twice; this is the {repeat} one]" if repeat else ""
            clock = local.replace(tzinfo=None).isoformat(sep=" ")
            lines.append(f"    {zone:<{width}}  {clock}  ({format_offset(local.utcoffset())}){note}")
    return "\n".join(lines)


def attendee_dict(zone, local, repeat):
    return {"zone": zone, "local": local.isoformat(), "repeat": repeat}


def as_dict(result, attendee_zones):
    return {
        "local": result.local.isoformat(),
        "zone": result.zone,
        "status": result.status,
        "shift_seconds": int(result.shift.total_seconds()),
        "utc": [format_utc(utc) for utc in result.utc],
        "offsets": [format_offset(offset) for offset in result.offsets],
        "next_valid": result.next_valid.isoformat() if result.next_valid else None,
        "attendees": [
            {"utc": format_utc(utc), "views": [attendee_dict(*row) for row in rows]}
            for utc, rows in views(result, attendee_zones)
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a local time in an IANA time zone for DST gaps and overlaps.")
    parser.add_argument("time", help='local time, "YYYY-MM-DD HH:MM[:SS]"')
    parser.add_argument("zone", help="IANA zone name, e.g. Europe/London")
    parser.add_argument(
        "--also",
        action="append",
        default=[],
        metavar="ZONE",
        help="show the same moment for an attendee in this zone (repeat for more)",
    )
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)
    try:
        result = resolve(args.time, args.zone)
        attendees = list(dict.fromkeys(find_zone(zone) for zone in args.also))
        if args.json:
            output = json.dumps(as_dict(result, attendees))
        else:
            output = describe(result) + ("\n" + describe_attendees(result, attendees) if attendees else "")
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(output)
    return 0 if result.status == "valid" else 1


if __name__ == "__main__":
    sys.exit(main())
