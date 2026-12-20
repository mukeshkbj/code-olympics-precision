from __future__ import annotations

import argparse
import json
import re
import sys

from tzcheck.core import InputError, find_zone, resolve
from tzcheck.render import as_dict, describe, describe_attendees, describe_weekly
from tzcheck.weekly import MAX_MEETINGS, weekly_report


def meeting_count(text: str) -> int:
    if not re.fullmatch(r"[0-9]{1,6}", text):
        raise argparse.ArgumentTypeError(f"must be a whole number from 1 to {MAX_MEETINGS}, got {text[:40]!r}")
    return int(text)


def build_parser() -> argparse.ArgumentParser:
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
        type=meeting_count,
        metavar="N",
        help="treat the time as a weekly meeting and report how attendees' local times drift over N meetings",
    )
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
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
    problem = result.status != "valid" or bool(report and report.issues)
    return 1 if problem else 0
