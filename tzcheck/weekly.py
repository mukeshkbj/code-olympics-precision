from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone

from tzcheck.core import InputError, Resolution, classify, local_view

MAX_MEETINGS = 520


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
    issues: tuple[Resolution, ...]
    attendees: dict[str, tuple[Period, ...]]
    repeats: tuple[tuple[str, date, str], ...]


def wall_clock(day_offset: int, local: datetime) -> timedelta:
    return timedelta(days=day_offset, hours=local.hour, minutes=local.minute, seconds=local.second)


def attendee_periods(
    scheduled: list[datetime], instants: list[datetime], zone: str
) -> tuple[tuple[Period, ...], tuple[tuple[str, date, str], ...]]:
    periods: list[Period] = []
    repeats = []
    for when, instant in zip(scheduled, instants):
        local, repeat = local_view(instant, zone)
        day_offset = (local.date() - when.date()).days
        if repeat:
            repeats.append((zone, local.date(), repeat))
        last = periods[-1] if periods else None
        same = last and (last.day_offset, last.local.time(), last.local.utcoffset()) == (
            day_offset,
            local.time(),
            local.utcoffset(),
        )
        if same:
            periods[-1] = replace(last, last=when.date(), meetings=last.meetings + 1)
        else:
            shift = wall_clock(day_offset, local) - wall_clock(last.day_offset, last.local) if last else None
            periods.append(Period(when.date(), when.date(), 1, local, day_offset, shift))
    return tuple(periods), tuple(repeats)


def weekly_report(start: datetime, zone: str, meetings: int, attendee_zones: list[str]) -> WeeklyReport:
    if not 1 <= meetings <= MAX_MEETINGS:
        raise InputError(f"--weekly must be a whole number from 1 to {MAX_MEETINGS}")
    try:
        scheduled = [start + timedelta(weeks=week) for week in range(meetings)]
    except OverflowError:
        raise InputError("the weekly series runs past year 9999") from None
    results = [classify(when, zone) for when in scheduled]
    # RFC 5545, which calendars follow: a repeated time means its first occurrence, and a skipped
    # time uses the offset from before the gap. Those are the fold=0 reading, utc[0] here.
    instants = [r.utc[0] if r.utc else r.next_valid.astimezone(timezone.utc) for r in results]
    attendees: dict[str, tuple[Period, ...]] = {}
    repeats: tuple[tuple[str, date, str], ...] = ()
    for attendee in attendee_zones:
        attendees[attendee], found = attendee_periods(scheduled, instants, attendee)
        repeats += found
    issues = tuple(r for r in results if r.status != "valid")
    return WeeklyReport(start, zone, meetings, scheduled[-1].date(), issues, attendees, repeats)
