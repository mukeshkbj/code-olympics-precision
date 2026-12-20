from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, available_timezones

# `from __future__ import annotations` above keeps `datetime | None` working on Python 3.9.
PAD = " \t\r\n"
MAX_MEETINGS = 520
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
    return classify(parse_local(text), find_zone(zone_name))


def classify(local, key):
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


def as_dict(result, attendee_zones, report=None):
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
        "weekly": weekly_dict(report) if report else None,
    }


@dataclass(frozen=True)
class Period:
    first: date
    last: date
    meetings: int
    local: datetime
    day_offset: int
    shift: timedelta | None


@dataclass(frozen=True)
class WeeklyReport:
    start: datetime
    zone: str
    meetings: int
    last: date
    issues: list[Resolution]
    attendees: dict[str, list[Period]]
    repeats: list[tuple[str, date, str]]


def wall_clock(day_offset, local):
    return timedelta(days=day_offset, hours=local.hour, minutes=local.minute, seconds=local.second)


def attendee_periods(scheduled, instants, zone):
    periods, repeats = [], []
    for when, instant in zip(scheduled, instants):
        local, repeat = local_view(instant, zone)
        day_offset = (local.date() - when.date()).days
        if repeat:
            repeats.append((zone, when.date(), repeat))
        last = periods[-1] if periods else None
        if last and (last.day_offset, last.local.time()) == (day_offset, local.time()):
            periods[-1] = replace(last, last=when.date(), meetings=last.meetings + 1)
        else:
            shift = wall_clock(day_offset, local) - wall_clock(last.day_offset, last.local) if last else None
            periods.append(Period(when.date(), when.date(), 1, local, day_offset, shift))
    return periods, repeats


def weekly_report(start, zone, meetings, attendee_zones):
    if not 1 <= meetings <= MAX_MEETINGS:
        raise InputError(f"--weekly must be between 1 and {MAX_MEETINGS}")
    try:
        scheduled = [start + timedelta(weeks=week) for week in range(meetings)]
    except OverflowError:
        raise InputError("the weekly series runs past year 9999") from None
    results = [classify(when, zone) for when in scheduled]
    # RFC 5545, which calendars follow: a repeated time means its first occurrence, and a skipped
    # time uses the offset from before the gap. Those are the fold=0 reading, utc[0] here.
    instants = [r.utc[0] if r.utc else r.next_valid.astimezone(timezone.utc) for r in results]
    attendees, repeats = {}, []
    for attendee in attendee_zones:
        attendees[attendee], found = attendee_periods(scheduled, instants, attendee)
        repeats += found
    issues = [r for r in results if r.status != "valid"]
    return WeeklyReport(start, zone, meetings, scheduled[-1].date(), issues, attendees, repeats)


def clock(moment):
    return moment.strftime("%H:%M:%S" if moment.second else "%H:%M")


def describe_period(period):
    count = f"{period.meetings} meeting" + ("" if period.meetings == 1 else "s")
    day = f" {period.day_offset:+d}d" if period.day_offset else ""
    shift = ""
    if period.shift is not None:
        sign = "-" if period.shift < timedelta(0) else "+"
        shift = f"   shift {sign}{format_shift(abs(period.shift))}"
    zone_time = f"{clock(period.local)}{day}  ({format_offset(period.local.utcoffset())})"
    return f"  {period.first} .. {period.last}  {count:>11}  {zone_time}{shift}"


def describe_issue(issue):
    when = f"{issue.local.date()} {clock(issue.local)}"
    if issue.status == "gap":
        runs_at = clock(issue.next_valid)
        return f"  {when} does not exist; the meeting runs at {runs_at} (RFC 5545 uses the offset before the gap)"
    return f"  {when} happens twice; the first occurrence is used (RFC 5545)"


def describe_weekly(report):
    start = report.start.isoformat(sep=" ")
    head = f"Weekly from {start} in {report.zone}: {report.meetings} meetings, last on {report.last}"
    if report.issues:
        lines = [head, f"The organiser's own clock ({report.zone}) has problem weeks:"]
        lines += [describe_issue(issue) for issue in report.issues]
    else:
        lines = [head, f"The organiser's own clock ({report.zone}) has no skipped or repeated meeting times."]
    for zone, periods in report.attendees.items():
        lines.append(zone)
        lines += [describe_period(period) for period in periods]
    if any(period.day_offset for periods in report.attendees.values() for period in periods):
        lines.append("+1d: the next day on the attendee's calendar. -1d: the day before. Compared with the organiser.")
    for zone, day, repeat in report.repeats:
        lines.append(f"Note: on {day} the {zone} clock time happens twice; the meeting is the {repeat} one.")
    return "\n".join(lines)


def weekly_dict(report):
    return {
        "meetings": report.meetings,
        "last": report.last.isoformat(),
        "organiser_issues": [{"local": issue.local.isoformat(), "status": issue.status} for issue in report.issues],
        "attendees": [
            {
                "zone": zone,
                "periods": [
                    {
                        "first": period.first.isoformat(),
                        "last": period.last.isoformat(),
                        "meetings": period.meetings,
                        "local": period.local.isoformat(),
                        "day_offset": period.day_offset,
                        "shift_seconds": None if period.shift is None else int(period.shift.total_seconds()),
                    }
                    for period in periods
                ],
            }
            for zone, periods in report.attendees.items()
        ],
        "repeats": [{"zone": zone, "date": day.isoformat(), "which": which} for zone, day, which in report.repeats],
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
    parser.add_argument(
        "--weekly",
        type=int,
        metavar="N",
        help="treat the time as a weekly meeting and report how attendees' local times drift over N meetings",
    )
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)
    try:
        result = resolve(args.time, args.zone)
        attendees = list(dict.fromkeys(find_zone(zone) for zone in args.also))
        report = None
        if args.weekly is not None:
            report = weekly_report(result.local, result.zone, args.weekly, attendees)
        if args.json:
            output = json.dumps(as_dict(result, attendees, report))
        elif report:
            output = describe(result) + "\n" + describe_weekly(report)
        else:
            output = describe(result) + ("\n" + describe_attendees(result, attendees) if attendees else "")
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(output)
    return 0 if result.status == "valid" else 1


if __name__ == "__main__":
    sys.exit(main())
