import argparse
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, available_timezones

TIME_RE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})[T ]([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?")
ZONES = {name.lower(): name for name in available_timezones()}


class InputError(ValueError):
    pass


@dataclass(frozen=True)
class Resolution:
    status: str
    local: datetime
    zone: str
    utc: tuple
    offsets: tuple
    shift: timedelta
    next_valid: datetime | None = None


def parse_local(text):
    match = TIME_RE.fullmatch(text.strip())
    if not match:
        raise InputError(f"time must look like YYYY-MM-DD HH:MM[:SS], got {text[:40]!r}")
    try:
        return datetime(*(int(part or 0) for part in match.groups()))
    except ValueError as error:
        raise InputError(f"{text.strip()!r} is not a real date or time: {error}") from None


def find_zone(name):
    canonical = ZONES.get(name.strip().lower())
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
    shift = abs(offsets[0] - offsets[1])
    if shift == timedelta(0):
        return Resolution("valid", local, key, utcs[:1], offsets[:1], shift)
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


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a local time in an IANA time zone for DST gaps and overlaps.")
    parser.add_argument("time", help='local time, "YYYY-MM-DD HH:MM[:SS]"')
    parser.add_argument("zone", help="IANA zone name, e.g. Europe/London")
    args = parser.parse_args(argv)
    try:
        result = resolve(args.time, args.zone)
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(describe(result))
    return 0 if result.status == "valid" else 1


if __name__ == "__main__":
    sys.exit(main())
