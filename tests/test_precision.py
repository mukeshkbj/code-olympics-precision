import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from tzcheck import core
from tzcheck.cli import main
from tzcheck.core import InputError, resolve
from tzcheck.render import describe, format_utc

ROOT = Path(__file__).resolve().parent.parent


def readings(text, zone):
    result = resolve(text, zone)
    return result.status, [format_utc(utc) for utc in result.utc]


def next_valid(text, zone):
    result = resolve(text, zone)
    return result.status, result.next_valid.isoformat()


class TestValidTimes(unittest.TestCase):
    def test_unambiguous_times(self):
        cases = [
            ("2026-07-01 12:00", "America/New_York", "2026-07-01T16:00:00Z"),
            ("2026-01-15 12:00", "America/New_York", "2026-01-15T17:00:00Z"),
            ("2026-06-15 12:00", "UTC", "2026-06-15T12:00:00Z"),
            ("2026-06-15 12:00", "Asia/Tokyo", "2026-06-15T03:00:00Z"),
            ("2026-07-01T12:00:30", "Europe/London", "2026-07-01T11:00:30Z"),
        ]
        for text, zone, expected in cases:
            with self.subTest(text=text, zone=zone):
                self.assertEqual(readings(text, zone), ("valid", [expected]))

    def test_half_hour_and_45_minute_offsets(self):
        cases = [
            ("2026-06-15 12:00", "Asia/Kolkata", "2026-06-15T06:30:00Z"),
            ("2026-06-15 12:00", "Asia/Kathmandu", "2026-06-15T06:15:00Z"),
            ("2026-01-15 12:00", "Australia/Adelaide", "2026-01-15T01:30:00Z"),
            ("2026-07-15 12:00", "Australia/Adelaide", "2026-07-15T02:30:00Z"),
            ("2026-01-15 12:00", "Pacific/Chatham", "2026-01-14T22:15:00Z"),
            ("2026-07-15 12:00", "Pacific/Chatham", "2026-07-14T23:15:00Z"),
            ("2026-01-15 12:00", "America/St_Johns", "2026-01-15T15:30:00Z"),
        ]
        for text, zone, expected in cases:
            with self.subTest(zone=zone, text=text):
                self.assertEqual(readings(text, zone), ("valid", [expected]))

    def test_zone_names_ignore_case_and_padding(self):
        self.assertEqual(readings("2026-07-01 12:00", " europe/LONDON "), ("valid", ["2026-07-01T11:00:00Z"]))

    def test_time_padding_is_ignored(self):
        self.assertEqual(readings("  2026-07-01 12:00\n", "UTC"), ("valid", ["2026-07-01T12:00:00Z"]))

    def test_historical_local_mean_time_uses_seconds_offset(self):
        self.assertEqual(readings("1800-06-01 12:00", "Europe/London"), ("valid", ["1800-06-01T12:01:15Z"]))
        self.assertIn("(UTC-00:01:15)", describe(resolve("1800-06-01 12:00", "Europe/London")))

    def test_legacy_link_names_are_accepted(self):
        cases = [
            ("2026-07-01 12:00", "Singapore", "2026-07-01T04:00:00Z"),
            ("2026-07-01 12:00", "Japan", "2026-07-01T03:00:00Z"),
            ("2026-07-01 12:00", "GB", "2026-07-01T11:00:00Z"),
            ("2026-07-01 12:00", "NZ", "2026-07-01T00:00:00Z"),
            ("2026-07-01 12:00", "Turkey", "2026-07-01T09:00:00Z"),
            ("2026-01-15 12:00", "Cuba", "2026-01-15T17:00:00Z"),
            ("2026-01-15 12:00", "Egypt", "2026-01-15T10:00:00Z"),
            ("2026-07-01 12:00", "US/Eastern", "2026-07-01T16:00:00Z"),
            ("2026-07-01 12:00", "Zulu", "2026-07-01T12:00:00Z"),
        ]
        for text, zone, expected in cases:
            with self.subTest(zone=zone):
                self.assertEqual(readings(text, zone), ("valid", [expected]))


class TestGaps(unittest.TestCase):
    def test_spring_forward_gaps(self):
        cases = [
            ("2026-03-08 02:30", "America/New_York", "2026-03-08T03:30:00-04:00"),
            ("2026-03-29 01:30", "Europe/London", "2026-03-29T02:30:00+01:00"),
            ("2026-03-29 02:30", "Europe/Berlin", "2026-03-29T03:30:00+02:00"),
            ("2026-10-04 02:30", "Australia/Sydney", "2026-10-04T03:30:00+11:00"),
        ]
        for text, zone, expected in cases:
            with self.subTest(zone=zone):
                self.assertEqual(next_valid(text, zone), ("gap", expected))

    def test_gap_has_no_utc_reading(self):
        self.assertEqual(readings("2026-03-08 02:30", "America/New_York"), ("gap", []))

    def test_gap_edges_new_york(self):
        cases = [
            ("2026-03-08 01:59:59", "valid", ["2026-03-08T06:59:59Z"]),
            ("2026-03-08 02:00:00", "gap", []),
            ("2026-03-08 02:59:59", "gap", []),
            ("2026-03-08 03:00:00", "valid", ["2026-03-08T07:00:00Z"]),
        ]
        for text, status, utc in cases:
            with self.subTest(text=text):
                self.assertEqual(readings(text, "America/New_York"), (status, utc))

    def test_gap_edges_london(self):
        cases = [
            ("2026-03-29 00:59:59", "valid", ["2026-03-29T00:59:59Z"]),
            ("2026-03-29 01:00:00", "gap", []),
            ("2026-03-29 02:00:00", "valid", ["2026-03-29T01:00:00Z"]),
        ]
        for text, status, utc in cases:
            with self.subTest(text=text):
                self.assertEqual(readings(text, "Europe/London"), (status, utc))

    def test_negative_dst_zone_dublin(self):
        self.assertEqual(readings("2026-03-29 01:30", "Europe/Dublin"), ("gap", []))
        self.assertEqual(
            readings("2026-10-25 01:30", "Europe/Dublin"),
            ("overlap", ["2026-10-25T00:30:00Z", "2026-10-25T01:30:00Z"]),
        )

    def test_half_hour_gap_lord_howe(self):
        self.assertEqual(readings("2026-10-04 01:59:59", "Australia/Lord_Howe")[0], "valid")
        self.assertEqual(next_valid("2026-10-04 02:15", "Australia/Lord_Howe"), ("gap", "2026-10-04T02:45:00+11:00"))
        self.assertEqual(readings("2026-10-04 02:30", "Australia/Lord_Howe"), ("valid", ["2026-10-03T15:30:00Z"]))
        self.assertEqual(resolve("2026-10-04 02:15", "Australia/Lord_Howe").shift.total_seconds(), 1800)

    def test_45_minute_zone_gap_chatham(self):
        self.assertEqual(next_valid("2026-09-27 03:15", "Pacific/Chatham"), ("gap", "2026-09-27T04:15:00+13:45"))

    def test_whole_day_skipped_samoa(self):
        self.assertEqual(readings("2011-12-29 12:00", "Pacific/Apia"), ("valid", ["2011-12-29T22:00:00Z"]))
        self.assertEqual(next_valid("2011-12-30 12:00", "Pacific/Apia"), ("gap", "2011-12-31T12:00:00+14:00"))
        self.assertEqual(readings("2011-12-31 00:00", "Pacific/Apia"), ("valid", ["2011-12-30T10:00:00Z"]))


class TestOverlaps(unittest.TestCase):
    def test_fall_back_overlaps_return_both_utc_times_earliest_first(self):
        cases = [
            ("2026-11-01 01:30", "America/New_York", ["2026-11-01T05:30:00Z", "2026-11-01T06:30:00Z"]),
            ("2026-10-25 01:30", "Europe/London", ["2026-10-25T00:30:00Z", "2026-10-25T01:30:00Z"]),
            ("2026-10-25 02:30", "Europe/Berlin", ["2026-10-25T00:30:00Z", "2026-10-25T01:30:00Z"]),
            ("2026-04-05 02:30", "Australia/Sydney", ["2026-04-04T15:30:00Z", "2026-04-04T16:30:00Z"]),
        ]
        for text, zone, expected in cases:
            with self.subTest(zone=zone):
                self.assertEqual(readings(text, zone), ("overlap", expected))

    def test_overlap_offsets_and_size(self):
        result = resolve("2026-11-01 01:30", "America/New_York")
        self.assertEqual([o.total_seconds() for o in result.offsets], [-4 * 3600, -5 * 3600])
        self.assertEqual(result.shift.total_seconds(), 3600)

    def test_overlap_edges_new_york(self):
        cases = [
            ("2026-11-01 00:59:59", "valid", ["2026-11-01T04:59:59Z"]),
            ("2026-11-01 01:00:00", "overlap", ["2026-11-01T05:00:00Z", "2026-11-01T06:00:00Z"]),
            ("2026-11-01 01:59:59", "overlap", ["2026-11-01T05:59:59Z", "2026-11-01T06:59:59Z"]),
            ("2026-11-01 02:00:00", "valid", ["2026-11-01T07:00:00Z"]),
        ]
        for text, status, utc in cases:
            with self.subTest(text=text):
                self.assertEqual(readings(text, "America/New_York"), (status, utc))

    def test_overlap_edges_london(self):
        cases = [
            ("2026-10-25 00:59:59", "valid", ["2026-10-24T23:59:59Z"]),
            ("2026-10-25 01:00:00", "overlap", ["2026-10-25T00:00:00Z", "2026-10-25T01:00:00Z"]),
            ("2026-10-25 02:00:00", "valid", ["2026-10-25T02:00:00Z"]),
        ]
        for text, status, utc in cases:
            with self.subTest(text=text):
                self.assertEqual(readings(text, "Europe/London"), (status, utc))

    def test_half_hour_overlap_lord_howe(self):
        self.assertEqual(readings("2026-04-05 01:29:59", "Australia/Lord_Howe"), ("valid", ["2026-04-04T14:29:59Z"]))
        self.assertEqual(
            readings("2026-04-05 01:45", "Australia/Lord_Howe"),
            ("overlap", ["2026-04-04T14:45:00Z", "2026-04-04T15:15:00Z"]),
        )
        self.assertEqual(readings("2026-04-05 02:00", "Australia/Lord_Howe"), ("valid", ["2026-04-04T15:30:00Z"]))

    def test_45_minute_zone_overlap_chatham(self):
        self.assertEqual(
            readings("2026-04-05 03:00", "Pacific/Chatham"),
            ("overlap", ["2026-04-04T13:15:00Z", "2026-04-04T14:15:00Z"]),
        )


class TestLeapDays(unittest.TestCase):
    def test_real_leap_days(self):
        for year in (2024, 2028, 2000):
            with self.subTest(year=year):
                self.assertEqual(readings(f"{year}-02-29 12:00", "UTC"), ("valid", [f"{year}-02-29T12:00:00Z"]))

    def test_fake_leap_days_are_rejected(self):
        for year in (2026, 2100, 1900):
            with self.subTest(year=year):
                with self.assertRaises(InputError):
                    resolve(f"{year}-02-29 12:00", "UTC")

    def test_leap_day_crossing_into_march(self):
        self.assertEqual(readings("2028-02-29 23:30", "America/New_York"), ("valid", ["2028-03-01T04:30:00Z"]))
        self.assertEqual(readings("2028-02-29 23:30", "Asia/Kolkata"), ("valid", ["2028-02-29T18:00:00Z"]))

    def test_day_after_leap_day_rolls_correctly(self):
        self.assertEqual(readings("2028-03-01 00:00", "UTC"), ("valid", ["2028-03-01T00:00:00Z"]))
        with self.assertRaises(InputError):
            resolve("2028-02-30 00:00", "UTC")


class TestHostileInput(unittest.TestCase):
    def test_bad_times_are_rejected(self):
        bad = [
            "",
            "   ",
            "garbage",
            "2026-03-08",
            "2026-03-08 02",
            "2026-13-01 10:00",
            "2026-00-10 10:00",
            "2026-04-31 10:00",
            "2026-01-00 10:00",
            "2026-03-08 24:00",
            "2026-03-08 25:00",
            "2026-03-08 10:60",
            "2026-03-08 23:59:60",
            "0000-01-01 10:00",
            "10000-01-01 10:00",
            "26-03-08 10:00",
            "2026/03/08 10:00",
            "2026-03-08t10:00",
            "2026-03-0810:00",
            "2026-03-08  10:00",
            "2026-03-08 10:00:00.5",
            "2026-03-08 10:00Z",
            "2026-03-08 10:00+01:00",
            "2026-03-08 10:00 PM",
            "2026-03-08\n10:00",
            "\u00a02026-03-08 10:00",
            "2026-03-08 10:00\u3000",
            "2026-03-08 10:00\x00",
            "２０２６-03-08 10:00",
            "2026-03-08 10:00; DROP TABLE",
            "-2026-03-08 10:00",
            "9" * 1_000_000,
        ]
        for text in bad:
            with self.subTest(text=text[:30]):
                with self.assertRaises(InputError):
                    resolve(text, "UTC")

    def test_bad_zones_are_rejected(self):
        bad = [
            "",
            "Nowhere/City",
            "Europe/Londn",
            "London",
            "../../etc/passwd",
            "/etc/localtime",
            "localtime",
            "Europe/London\x00",
            "UTC+5",
            "+05:30",
            "EST",
            "PST",
            "IST",
            "CET",
            "EST5EDT",
            "Factory",
            "Singapore City",
            "Z" * 1_000_000,
        ]
        for zone in bad:
            with self.subTest(zone=zone[:30]):
                with self.assertRaises(InputError):
                    resolve("2026-03-08 10:00", zone)

    def test_missing_tz_database_gets_a_helpful_message(self):
        with mock.patch.dict(core.ZONES, clear=True):
            with self.assertRaisesRegex(InputError, "pip install tzdata"):
                resolve("2026-07-01 12:00", "Europe/London")

    def test_error_messages_stay_short_for_huge_input(self):
        for text, zone in [("9" * 1_000_000, "UTC"), ("2026-03-08 10:00", "Z" * 1_000_000)]:
            with self.assertRaises(InputError) as caught:
                resolve(text, zone)
            self.assertLess(len(str(caught.exception)), 200)

    def test_bare_utc_and_gmt_are_accepted(self):
        for zone in ("UTC", "utc", "GMT"):
            self.assertEqual(readings("2026-07-01 12:00", zone), ("valid", ["2026-07-01T12:00:00Z"]))

    def test_times_beyond_utc_range_are_rejected(self):
        for text, zone in [("9999-12-31 23:59", "America/New_York"), ("0001-01-01 00:00", "Asia/Kolkata")]:
            with self.subTest(text=text):
                with self.assertRaises(InputError):
                    resolve(text, zone)

    def test_extreme_but_representable_years_work(self):
        self.assertEqual(readings("9999-12-31 12:00", "UTC")[0], "valid")
        self.assertEqual(readings("0001-01-02 12:00", "UTC")[0], "valid")

    def test_far_future_uses_the_rule_not_a_table(self):
        self.assertEqual(readings("2090-07-01 12:00", "America/New_York"), ("valid", ["2090-07-01T16:00:00Z"]))


class TestCommandLine(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(list(args))
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.run_cli("2026-06-01 12:00", "UTC")[0], 0)
        self.assertEqual(self.run_cli("2026-11-01 01:30", "America/New_York")[0], 1)
        self.assertEqual(self.run_cli("2026-03-08 02:30", "America/New_York")[0], 1)
        self.assertEqual(self.run_cli("2026-02-30 12:00", "UTC")[0], 2)
        self.assertEqual(self.run_cli("2026-06-01 12:00")[0], 2)

    def test_overlap_output_lists_both_utc_times(self):
        _, out, _ = self.run_cli("2026-11-01 01:30", "America/New_York")
        self.assertIn("AMBIGUOUS", out)
        self.assertIn("2026-11-01T05:30:00Z  (UTC-04:00)", out)
        self.assertIn("2026-11-01T06:30:00Z  (UTC-05:00)", out)

    def test_gap_output_names_the_skipped_time(self):
        _, out, _ = self.run_cli("2026-10-04 02:15", "Australia/Lord_Howe")
        self.assertIn("DOES NOT EXIST", out)
        self.assertIn("clocks go forward 0h30m", out)
        self.assertIn("2026-10-04 02:45:00", out)

    def test_error_goes_to_stderr(self):
        code, out, err = self.run_cli("nope", "UTC")
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("error:"))

    def test_runs_as_a_script(self):
        done = subprocess.run(
            [sys.executable, str(ROOT / "precision.py"), "2026-11-01 01:30", "America/New_York"],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        self.assertEqual(done.returncode, 1)
        self.assertIn("first  occurrence: 2026-11-01T05:30:00Z", done.stdout)

    def test_attendees_for_a_valid_time(self):
        code, out, _ = self.run_cli(
            "2026-10-25 09:00", "Europe/London", "--also", "America/New_York", "--also", "Asia/Kathmandu"
        )
        self.assertEqual(code, 0)
        self.assertIn("America/New_York  2026-10-25 05:00:00  (UTC-04:00)", out)
        self.assertIn("Asia/Kathmandu    2026-10-25 14:45:00  (UTC+05:45)", out)

    def test_attendees_for_each_reading_of_an_overlap(self):
        _, out, _ = self.run_cli("2026-11-01 01:30", "America/New_York", "--also", "Asia/Kolkata")
        self.assertIn("attendees if first occurrence (2026-11-01T05:30:00Z)", out)
        self.assertIn("Asia/Kolkata  2026-11-01 11:00:00  (UTC+05:30)", out)
        self.assertIn("attendees if second occurrence (2026-11-01T06:30:00Z)", out)
        self.assertIn("Asia/Kolkata  2026-11-01 12:00:00  (UTC+05:30)", out)

    def test_attendees_for_a_gap_use_the_next_valid_time(self):
        _, out, _ = self.run_cli("2026-03-08 02:30", "America/New_York", "--also", "Europe/London")
        self.assertIn("attendees at the next valid time (2026-03-08T07:30:00Z)", out)

    def test_attendee_whose_own_clock_repeats_is_flagged(self):
        _, out, _ = self.run_cli("2026-10-25 00:30", "UTC", "--also", "Europe/London")
        self.assertIn("2026-10-25 01:30:00  (UTC+01:00)  [this local time happens twice; this is the first one]", out)
        _, out, _ = self.run_cli("2026-10-25 01:30", "UTC", "--also", "Europe/London")
        self.assertIn("2026-10-25 01:30:00  (UTC+00:00)  [this local time happens twice; this is the second one]", out)
        _, out, _ = self.run_cli("2026-10-25 02:30", "UTC", "--also", "Europe/London")
        self.assertNotIn("happens twice", out)

    def test_options_may_come_before_the_positional_arguments(self):
        code, out, _ = self.run_cli("--also", "Asia/Kolkata", "--also", "UTC", "2026-06-15 12:00", "Europe/London")
        self.assertEqual(code, 0)
        self.assertIn("Asia/Kolkata  2026-06-15 16:30:00", out)

    def test_repeated_attendee_zones_print_once(self):
        also = ["--also", "Asia/Kolkata", "--also", "asia/kolkata ", "--also", "Asia/Kolkata"]
        _, out, _ = self.run_cli("2026-06-15 12:00", "UTC", *also)
        self.assertEqual(out.count("Asia/Kolkata"), 1)

    def test_bad_attendee_zone_or_range_is_an_input_error(self):
        self.assertEqual(self.run_cli("2026-07-01 12:00", "UTC", "--also", "Nowhere/X")[0], 2)
        self.assertEqual(self.run_cli("9999-12-31 12:00", "UTC", "--also", "Pacific/Kiritimati")[0], 2)

    def test_json_output(self):
        code, out, _ = self.run_cli("2026-11-01 01:30", "America/New_York", "--json", "--also", "Asia/Kolkata")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["status"], "overlap")
        self.assertEqual(data["utc"], ["2026-11-01T05:30:00Z", "2026-11-01T06:30:00Z"])
        self.assertEqual(data["offsets"], ["UTC-04:00", "UTC-05:00"])
        self.assertEqual(data["shift_seconds"], 3600)
        self.assertIsNone(data["next_valid"])
        self.assertEqual(
            data["attendees"][1]["views"][0],
            {"zone": "Asia/Kolkata", "local": "2026-11-01T12:00:00+05:30", "repeat": None},
        )

    def test_json_for_gap_and_valid(self):
        gap = json.loads(self.run_cli("2026-03-08 02:30", "America/New_York", "--json")[1])
        self.assertEqual((gap["status"], gap["utc"], gap["next_valid"]), ("gap", [], "2026-03-08T03:30:00-04:00"))
        valid = json.loads(self.run_cli("2026-06-15 12:00", "Asia/Kolkata", "--json")[1])
        self.assertEqual((valid["status"], valid["utc"], valid["attendees"]), ("valid", ["2026-06-15T06:30:00Z"], []))

    def test_unicode_and_huge_arguments_never_traceback(self):
        cases = (
            ["２０２６-03-08 10:00", "UTC"],
            ["2026-03-08 10:00", "Zürich/Stadt"],
            ["9" * 100_000, "UTC"],
            ["2026-03-08 10:00", "x" * 100_000],
        )
        for args in cases:
            with self.subTest(arg=args[0][:12] + args[1][:12]):
                command = [sys.executable, str(ROOT / "precision.py"), *args]
                done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
                self.assertEqual(done.returncode, 2)
                self.assertTrue(done.stderr.startswith("error:"), done.stderr[:200])
                self.assertNotIn("Traceback", done.stderr)

    def test_describe_overlap_and_gap_exact_text(self):
        self.assertEqual(
            describe(resolve("2026-11-01 01:30", "America/New_York")),
            "2026-11-01 01:30:00 in America/New_York: AMBIGUOUS, repeated time (clocks go back 1h)\n"
            "  first  occurrence: 2026-11-01T05:30:00Z  (UTC-04:00)\n"
            "  second occurrence: 2026-11-01T06:30:00Z  (UTC-05:00)",
        )
        self.assertEqual(
            describe(resolve("2026-03-08 02:30", "America/New_York")),
            "2026-03-08 02:30:00 in America/New_York: DOES NOT EXIST, skipped time (clocks go forward 1h)\n"
            "  next valid time: 2026-03-08 03:30:00  2026-03-08T07:30:00Z  (UTC-04:00)",
        )

    def test_describe_valid(self):
        self.assertEqual(
            describe(resolve("2026-06-15 12:00", "Asia/Kolkata")),
            "2026-06-15 12:00:00 in Asia/Kolkata: valid\n  UTC 2026-06-15T06:30:00Z  (UTC+05:30)",
        )


if __name__ == "__main__":
    unittest.main()
