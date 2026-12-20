import contextlib
import io
import json
import random
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from tzcheck.cli import main
from tzcheck.core import InputError, parse_local
from tzcheck.render import clock, describe_weekly
from tzcheck.weekly import MAX_MEETINGS, weekly_report
from tests.test_properties import EPOCH, ZONE_NAMES, offset_at, transitions

WEEK = 7 * 86400


def summary(report, zone):
    return [
        (str(p.first), str(p.last), p.meetings, clock(p.local), p.day_offset)
        for p in report.attendees[zone]
    ]


def report_for(text, zone, meetings, *attendees):
    return weekly_report(parse_local(text), zone, meetings, list(attendees))


class TestHandCheckedSeries(unittest.TestCase):
    def test_new_york_stand_up_seen_from_london(self):
        report = report_for("2026-03-02 09:00", "America/New_York", 40, "Europe/London")
        self.assertEqual(
            summary(report, "Europe/London"),
            [
                ("2026-03-02", "2026-03-02", 1, "14:00", 0),
                ("2026-03-09", "2026-03-23", 3, "13:00", 0),
                ("2026-03-30", "2026-10-19", 30, "14:00", 0),
                ("2026-10-26", "2026-10-26", 1, "13:00", 0),
                ("2026-11-02", "2026-11-30", 5, "14:00", 0),
            ],
        )
        shifts = [p.shift for p in report.attendees["Europe/London"]]
        self.assertEqual(shifts, [None] + [timedelta(hours=h) for h in (-1, 1, -1, 1)])
        self.assertEqual((report.last, report.issues, report.repeats), (datetime(2026, 11, 30).date(), (), ()))

    def test_text_report_for_the_london_stand_up(self):
        report = report_for("2026-03-02 09:00", "America/New_York", 40, "Europe/London")
        self.assertEqual(
            describe_weekly(report),
            "Weekly from 2026-03-02 09:00:00 in America/New_York: 40 meetings, last on 2026-11-30\n"
            "The organiser's own clock (America/New_York) has no skipped or repeated meeting times.\n"
            "Europe/London\n"
            "  2026-03-02 .. 2026-03-02    1 meeting  14:00  (UTC+00:00)\n"
            "  2026-03-09 .. 2026-03-23   3 meetings  13:00  (UTC+00:00)   shift -1h\n"
            "  2026-03-30 .. 2026-10-19  30 meetings  14:00  (UTC+01:00)   shift +1h\n"
            "  2026-10-26 .. 2026-10-26    1 meeting  13:00  (UTC+00:00)   shift -1h\n"
            "  2026-11-02 .. 2026-11-30   5 meetings  14:00  (UTC+00:00)   shift +1h",
        )

    def test_day_marker_is_explained_when_used(self):
        report = report_for("2026-03-02 09:00", "America/New_York", 2, "Australia/Sydney")
        self.assertIn("+Nd: N days later", describe_weekly(report))
        self.assertNotIn("+Nd:", describe_weekly(report_for("2026-03-02 09:00", "UTC", 2, "Asia/Kolkata")))

    def test_fixed_offset_attendee_drifts_only_with_the_organiser(self):
        report = report_for("2026-03-02 09:00", "America/New_York", 40, "Asia/Kolkata")
        self.assertEqual(
            summary(report, "Asia/Kolkata"),
            [
                ("2026-03-02", "2026-03-02", 1, "19:30", 0),
                ("2026-03-09", "2026-10-26", 34, "18:30", 0),
                ("2026-11-02", "2026-11-30", 5, "19:30", 0),
            ],
        )

    def test_attendee_across_the_date_line_changes_day(self):
        report = report_for("2026-03-02 09:00", "America/New_York", 6, "Australia/Sydney")
        self.assertEqual(
            summary(report, "Australia/Sydney"),
            [
                ("2026-03-02", "2026-03-02", 1, "01:00", 1),
                ("2026-03-09", "2026-03-30", 4, "00:00", 1),
                ("2026-04-06", "2026-04-06", 1, "23:00", 0),
            ],
        )

    def test_organiser_meeting_inside_a_skipped_hour(self):
        report = report_for("2026-03-01 02:30", "America/New_York", 5, "Europe/London")
        self.assertEqual([(str(i.local), i.status) for i in report.issues], [("2026-03-08 02:30:00", "gap")])
        self.assertEqual(clock(report.issues[0].next_valid), "03:30")
        self.assertEqual(
            summary(report, "Europe/London"),
            [
                ("2026-03-01", "2026-03-08", 2, "07:30", 0),
                ("2026-03-15", "2026-03-22", 2, "06:30", 0),
                ("2026-03-29", "2026-03-29", 1, "07:30", 0),
            ],
        )

    def test_organiser_meeting_inside_a_repeated_hour_uses_the_first_one(self):
        report = report_for("2026-10-25 01:30", "America/New_York", 3, "Europe/London")
        self.assertEqual([(str(i.local), i.status) for i in report.issues], [("2026-11-01 01:30:00", "overlap")])
        self.assertEqual(
            summary(report, "Europe/London"),
            [("2026-10-25", "2026-11-01", 2, "05:30", 0), ("2026-11-08", "2026-11-08", 1, "06:30", 0)],
        )

    def test_attendee_whose_clock_repeats_is_reported(self):
        report = report_for("2026-10-18 00:30", "UTC", 3, "Europe/London")
        self.assertEqual(
            summary(report, "Europe/London"),
            [("2026-10-18", "2026-10-25", 2, "01:30", 0), ("2026-11-01", "2026-11-01", 1, "00:30", 0)],
        )
        self.assertEqual([(z, str(d), w) for z, d, w in report.repeats], [("Europe/London", "2026-10-25", "first")])

    def test_no_attendees_still_reports_the_organiser(self):
        report = report_for("2026-03-01 02:30", "America/New_York", 3)
        self.assertEqual((len(report.issues), report.attendees), (1, {}))

    def test_half_hour_zone_organiser_and_attendee(self):
        report = report_for("2026-04-01 09:00", "Australia/Lord_Howe", 8, "Asia/Kathmandu")
        self.assertEqual(
            summary(report, "Asia/Kathmandu"),
            [("2026-04-01", "2026-04-01", 1, "03:45", 0), ("2026-04-08", "2026-05-20", 7, "04:15", 0)],
        )


class TestWeeklyInput(unittest.TestCase):
    def test_meeting_count_limits(self):
        for count in (0, -1, MAX_MEETINGS + 1, 10**9):
            with self.subTest(count=count):
                with self.assertRaises(InputError):
                    report_for("2026-03-02 09:00", "UTC", count)
        self.assertEqual(report_for("2026-03-02 09:00", "UTC", MAX_MEETINGS).meetings, MAX_MEETINGS)

    def test_series_that_runs_past_year_9999_is_an_input_error(self):
        with self.assertRaises(InputError):
            report_for("9999-12-20 09:00", "UTC", 5)

    def test_command_line(self):
        def run(*args):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    code = main(list(args))
                except SystemExit as stop:
                    code = stop.code
            return code, out.getvalue(), err.getvalue()

        code, out, _ = run("2026-03-02 09:00", "America/New_York", "--also", "Europe/London", "--weekly", "40")
        self.assertEqual(code, 0)
        self.assertIn("2026-03-09 .. 2026-03-23   3 meetings  13:00  (UTC+00:00)   shift -1h", out)
        self.assertIn("no skipped or repeated meeting times", out)
        code, out, _ = run("2026-03-01 02:30", "America/New_York", "--weekly", "3")
        self.assertEqual(code, 1)
        self.assertIn("2026-03-08 02:30 does not exist; the meeting runs at 03:30", out)
        for bad in ("0", "-3", "521", "x", "1.5"):
            self.assertEqual(run("2026-03-02 09:00", "UTC", "--weekly", bad)[0], 2, bad)

    def test_json(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["2026-10-18 00:30", "UTC", "--also", "Europe/London", "--weekly", "3", "--json"])
        data = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        weekly = data["weekly"]
        self.assertEqual((weekly["meetings"], weekly["last"], weekly["organiser_issues"]), (3, "2026-11-01", []))
        periods = weekly["attendees"][0]["periods"]
        self.assertEqual([(p["first"], p["last"], p["meetings"]) for p in periods],
                         [("2026-10-18", "2026-10-25", 2), ("2026-11-01", "2026-11-01", 1)])
        self.assertEqual(periods[1]["shift_seconds"], -3600)
        self.assertEqual(weekly["repeats"], [{"zone": "Europe/London", "date": "2026-10-25", "which": "first"}])
        single = json.loads(self.run_single())
        self.assertIsNone(single["weekly"])

    def run_single(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["2026-10-18 00:30", "UTC", "--json"])
        return out.getvalue()


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(args))
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue(), err.getvalue()


class TestReportedDefects(unittest.TestCase):
    def test_two_zones_that_change_together_keep_the_right_offset_per_period(self):
        report = report_for("2026-01-05 09:00", "America/New_York", 52, "America/Chicago")
        periods = report.attendees["America/Chicago"]
        self.assertEqual(
            [
                (str(p.first), str(p.last), p.meetings, clock(p.local), p.local.utcoffset().total_seconds() / 3600)
                for p in periods
            ],
            [
                ("2026-01-05", "2026-03-02", 9, "08:00", -6),
                ("2026-03-09", "2026-10-26", 34, "08:00", -5),
                ("2026-11-02", "2026-12-28", 9, "08:00", -6),
            ],
        )
        self.assertEqual([p.shift for p in periods], [None, timedelta(0), timedelta(0)])
        _, out, _ = run_cli("2026-01-05 09:00", "America/New_York", "--also", "America/Chicago", "--weekly", "52")
        row = "2026-03-09 .. 2026-10-26  34 meetings  08:00  (UTC-05:00)   same clock time, new UTC offset"
        self.assertIn(row, out)

    def test_one_meeting_is_singular(self):
        _, out, _ = run_cli("2026-03-02 09:00", "America/New_York", "--weekly", "1")
        self.assertIn("in America/New_York: 1 meeting, last on 2026-03-02", out)
        self.assertNotIn("1 meetings", out)

    def test_exit_code_is_1_when_any_meeting_is_in_a_skipped_or_repeated_hour(self):
        self.assertEqual(run_cli("2026-10-25 01:30", "America/New_York", "--weekly", "2")[0], 1)
        self.assertEqual(run_cli("2026-10-25 01:30", "America/New_York", "--weekly", "1")[0], 0)
        self.assertEqual(run_cli("2026-03-01 02:30", "America/New_York", "--weekly", "3")[0], 1)
        drift_only = run_cli("2026-03-02 09:00", "America/New_York", "--also", "Europe/London", "--weekly", "40")
        self.assertEqual(drift_only[0], 0)

    def test_meeting_limit_is_exactly_520(self):
        code, out, _ = run_cli("2026-03-02 09:00", "UTC", "--weekly", "520")
        self.assertEqual(code, 0)
        self.assertIn("520 meetings, last on 2036-02-11", out)
        self.assertEqual(run_cli("2026-03-02 09:00", "UTC", "--weekly", "521")[0], 2)
        self.assertEqual(report_for("2026-03-02 09:00", "UTC", 520).meetings, 520)
        with self.assertRaises(InputError):
            report_for("2026-03-02 09:00", "UTC", 521)

    def test_meeting_count_accepts_only_plain_ascii_digits(self):
        for bad in ("5_0", "\u0663", "\uff10\uff15", " 5", "+5", "1e3", "0x10", "", "-3", "1.5", "9" * 5000):
            with self.subTest(bad=bad[:12]):
                code, out, err = run_cli("2026-03-02 09:00", "UTC", "--weekly", bad)
                self.assertEqual((code, out), (2, ""))
                self.assertLess(len(err), 400)
        self.assertEqual(run_cli("2026-03-02 09:00", "UTC", "--weekly", "007")[0], 0)

    def test_day_markers_up_to_two_days_either_way(self):
        _, out, _ = run_cli("2026-12-28 23:30", "Pacific/Pago_Pago", "--also", "Pacific/Kiritimati", "--weekly", "3")
        self.assertIn("2026-12-28 .. 2027-01-11   3 meetings  00:30 +2d  (UTC+14:00)", out)
        _, out, _ = run_cli("2026-12-28 10:00", "Pacific/Kiritimati", "--also", "Pacific/Pago_Pago", "--weekly", "2")
        self.assertIn("2026-12-28 .. 2027-01-04   2 meetings  09:00 -1d  (UTC-11:00)", out)
        self.assertIn("+Nd: N days later on the attendee's calendar than the organiser's. -Nd: N days earlier.", out)

    def test_repeat_note_uses_the_attendee_calendar_date(self):
        code, out, _ = run_cli("2026-10-24 13:30", "Pacific/Pago_Pago", "--also", "Europe/London", "--weekly", "1")
        self.assertEqual(code, 0)
        self.assertIn("01:30 +1d  (UTC+01:00)", out)
        note = "Note: on 2026-10-25 the Europe/London clock time happens twice; the meeting is the first one."
        self.assertIn(note, out)

    def test_half_hour_shift_and_seconds_are_shown(self):
        report = report_for("2026-04-01 09:00", "Australia/Lord_Howe", 8, "Asia/Kathmandu")
        self.assertEqual([p.shift for p in report.attendees["Asia/Kathmandu"]], [None, timedelta(minutes=30)])
        _, out, _ = run_cli("2026-04-01 09:00", "Australia/Lord_Howe", "--also", "Asia/Kathmandu", "--weekly", "8")
        self.assertIn("7 meetings  04:15  (UTC+05:45)   shift +0h30m", out)
        _, out, _ = run_cli("2026-03-02 09:00:30", "UTC", "--also", "Asia/Kolkata", "--weekly", "1")
        self.assertIn("1 meeting  14:30:30  (UTC+05:30)", out)

    def test_json_carries_day_offset_and_organiser_issues(self):
        also = ["--also", "Australia/Sydney", "--weekly", "2", "--json"]
        _, out, _ = run_cli("2026-03-02 09:00", "America/New_York", *also)
        periods = json.loads(out)["weekly"]["attendees"][0]["periods"]
        self.assertEqual([p["day_offset"] for p in periods], [1, 1])
        _, out, _ = run_cli("2026-03-01 02:30", "America/New_York", "--weekly", "3", "--json")
        issues = json.loads(out)["weekly"]["organiser_issues"]
        self.assertEqual(issues, [{"local": "2026-03-08T02:30:00", "status": "gap"}])


def local_seconds(moment):
    return int((moment - EPOCH).total_seconds())


def oracle_instant(zone_name, local):
    zone = ZoneInfo(zone_name)
    offsets = {offset_at(zone, local + delta) for delta in range(-2 * 86400, 2 * 86400 + 1, 3600)}
    fits = [local - o for o in offsets if local - o + offset_at(zone, local - o) == local]
    if fits:
        return min(fits)
    return local - min(after for o in offsets if (after := offset_at(zone, local - o)) != o)


def oracle_periods(anchor, attendee, start, meetings):
    attendee_zone = ZoneInfo(attendee)
    periods = []
    for week in range(meetings):
        scheduled = local_seconds(start) + week * WEEK
        instant = oracle_instant(anchor, scheduled)
        wall = instant + offset_at(attendee_zone, instant)
        key = (wall // 86400 - scheduled // 86400, wall % 86400, offset_at(attendee_zone, instant))
        if periods and tuple(periods[-1][2:]) == key:
            periods[-1][1] += 1
        else:
            periods.append([week, 1, *key])
    return [tuple(p) for p in periods]


class TestAgainstIndependentOracle(unittest.TestCase):
    problem_weeks = 0

    def check(self, anchor, attendee, start, meetings):
        report = weekly_report(start, anchor, meetings, [attendee])
        self.problem_weeks += bool(report.issues)
        actual = [
            (
                (p.first - start.date()).days // 7,
                p.meetings,
                p.day_offset,
                p.local.hour * 3600 + p.local.minute * 60 + p.local.second,
                int(p.local.utcoffset().total_seconds()),
            )
            for p in report.attendees[attendee]
        ]
        self.assertEqual(actual, oracle_periods(anchor, attendee, start, meetings), (anchor, attendee, start))

    def test_random_zones_and_dates(self):
        rng = random.Random(21)
        for _ in range(150):
            anchor, attendee = rng.choice(ZONE_NAMES), rng.choice(ZONE_NAMES)
            start = datetime(1995, 1, 1) + timedelta(seconds=rng.randrange(40 * 365 * 86400))
            self.check(anchor, attendee, start, rng.randint(1, 60))

    def test_meetings_placed_inside_real_gaps_and_overlaps(self):
        rng = random.Random(22)
        for _ in range(250):
            anchor = rng.choice(ZONE_NAMES)
            changes = [c for c in transitions(ZoneInfo(anchor)) if 9.0e8 < c[0] < 2.05e9]
            if not changes:
                continue
            instant, before, after = rng.choice(changes)
            low, high = instant + min(before, after), instant + max(before, after)
            local = rng.randrange(low - 3600, high + 3600)
            start = EPOCH + timedelta(seconds=local - rng.randint(0, 3) * WEEK)
            self.check(anchor, rng.choice(ZONE_NAMES), start, 8)
        self.assertGreater(self.problem_weeks, 30)


if __name__ == "__main__":
    unittest.main()
