from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tzcheck.core import Resolution, local_view
from tzcheck.weekly import Period, WeeklyReport

LEGEND = (
    "+Nd: N days later on the attendee's calendar than the organiser's. -Nd: N days earlier. "
    "Offsets are UTC offsets."
)


def format_offset(offset: timedelta) -> str:
    seconds = int(offset.total_seconds())
    sign = "+" if seconds >= 0 else "-"
    hours, rest = divmod(abs(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f"UTC{sign}{hours:02}:{minutes:02}" + (f":{secs:02}" if secs else "")


def format_utc(utc: datetime) -> str:
    return utc.isoformat().replace("+00:00", "Z")


def format_shift(shift: timedelta) -> str:
    minutes = int(shift.total_seconds()) // 60
    return f"{minutes // 60}h{minutes % 60:02}m" if minutes % 60 else f"{minutes // 60}h"


def clock(moment: datetime) -> str:
    return moment.strftime("%H:%M:%S" if moment.second else "%H:%M")


def count_meetings(count: int) -> str:
    return f"{count} meeting" + ("" if count == 1 else "s")


def describe(result: Resolution) -> str:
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


def views(result: Resolution, attendee_zones: list[str]) -> list[tuple[datetime, list]]:
    if not attendee_zones:
        return []
    instants = result.utc or (result.next_valid.astimezone(timezone.utc),)
    return [(utc, [(zone, *local_view(utc, zone)) for zone in attendee_zones]) for utc in instants]


def describe_attendees(result: Resolution, attendee_zones: list[str]) -> str:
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
            wall = local.replace(tzinfo=None).isoformat(sep=" ")
            lines.append(f"    {zone:<{width}}  {wall}  ({format_offset(local.utcoffset())}){note}")
    return "\n".join(lines)


def describe_period(period: Period) -> str:
    day = f" {period.day_offset:+d}d" if period.day_offset else ""
    if period.shift is None:
        shift = ""
    elif period.shift == timedelta(0):
        shift = "   same clock time, new UTC offset"
    else:
        shift = f"   shift {'-' if period.shift < timedelta(0) else '+'}{format_shift(abs(period.shift))}"
    zone_time = f"{clock(period.local)}{day}  ({format_offset(period.local.utcoffset())})"
    return f"  {period.first} .. {period.last}  {count_meetings(period.meetings):>11}  {zone_time}{shift}"


def describe_issue(issue: Resolution) -> str:
    when = f"{issue.local.date()} {clock(issue.local)}"
    if issue.status == "gap":
        runs_at = clock(issue.next_valid)
        return f"  {when} does not exist; the meeting runs at {runs_at} (RFC 5545 uses the offset before the gap)"
    return f"  {when} happens twice; the first occurrence is used (RFC 5545)"


def describe_weekly(report: WeeklyReport) -> str:
    start = report.start.isoformat(sep=" ")
    head = f"Weekly from {start} in {report.zone}: {count_meetings(report.meetings)}, last on {report.last}"
    if report.issues:
        lines = [head, f"The organiser's own clock ({report.zone}) has problem weeks:"]
        lines += [describe_issue(issue) for issue in report.issues]
    else:
        lines = [head, f"The organiser's own clock ({report.zone}) has no skipped or repeated meeting times."]
    for zone, periods in report.attendees.items():
        lines.append(zone)
        lines += [describe_period(period) for period in periods]
    if any(period.day_offset for periods in report.attendees.values() for period in periods):
        lines.append(LEGEND)
    for zone, day, repeat in report.repeats:
        lines.append(f"Note: on {day} the {zone} clock time happens twice; the meeting is the {repeat} one.")
    return "\n".join(lines)


def attendee_dict(zone: str, local: datetime, repeat: str | None) -> dict:
    return {"zone": zone, "local": local.isoformat(), "repeat": repeat}


def period_dict(period: Period) -> dict:
    return {
        "first": period.first.isoformat(),
        "last": period.last.isoformat(),
        "meetings": period.meetings,
        "local": period.local.isoformat(),
        "day_offset": period.day_offset,
        "shift_seconds": None if period.shift is None else int(period.shift.total_seconds()),
    }


def weekly_dict(report: WeeklyReport) -> dict:
    return {
        "meetings": report.meetings,
        "last": report.last.isoformat(),
        "organiser_issues": [{"local": issue.local.isoformat(), "status": issue.status} for issue in report.issues],
        "attendees": [
            {"zone": zone, "periods": [period_dict(period) for period in periods]}
            for zone, periods in report.attendees.items()
        ],
        "repeats": [{"zone": zone, "date": day.isoformat(), "which": which} for zone, day, which in report.repeats],
    }


def as_dict(result: Resolution, attendee_zones: list[str], report: WeeklyReport | None = None) -> dict:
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
