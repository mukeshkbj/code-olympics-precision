import random
import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from tzcheck.core import ZONES, InputError, Resolution, resolve
from tzcheck.render import format_utc

EPOCH = datetime(1970, 1, 1)
UTC_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
START = -2208988800
END = 2145916800
WEEK = 7 * 86400
FORMAT = "%Y-%m-%d %H:%M:%S"
ZONE_NAMES = sorted(set(ZONES.values()))


def offset_at(zone, timestamp):
    if timestamp >= 0:
        moment = datetime.fromtimestamp(timestamp, zone)
    else:
        moment = (UTC_EPOCH + timedelta(seconds=timestamp)).astimezone(zone)
    return int(moment.utcoffset().total_seconds())


def transitions(zone):
    timestamp, before = START, offset_at(zone, START)
    while timestamp < END:
        following = timestamp + (WEEK if timestamp >= 0 else 4 * WEEK)
        if offset_at(zone, following) != before:
            low, high = timestamp, following
            while high - low > 1:
                middle = (low + high) // 2
                low, high = (middle, high) if offset_at(zone, middle) == before else (low, middle)
            yield high, before, offset_at(zone, high)
        timestamp, before = following, offset_at(zone, following)


def local_text(local_seconds):
    return (EPOCH + timedelta(seconds=local_seconds)).strftime(FORMAT)


def stamps(result):
    return [utc.timestamp() for utc in result.utc]


class TestEveryTransition(unittest.TestCase):
    def check(self, key, instant, before, after):
        zone, where = key, f"{key} at unix time {instant} ({before} -> {after})"
        size = abs(after - before)
        if after > before:
            low, high = instant + before, instant + after
            for local in {low, (low + high) // 2, high - 1}:
                result = resolve(local_text(local), zone)
                self.assertEqual(result.status, "gap", f"{where}, local {local_text(local)}")
                self.assertEqual(result.shift.total_seconds(), size, where)
                self.assertEqual(result.next_valid.replace(tzinfo=None), EPOCH + timedelta(seconds=local + size), where)
        else:
            low, high = instant + after, instant + before
            for local in {low, (low + high) // 2, high - 1}:
                result = resolve(local_text(local), zone)
                self.assertEqual(result.status, "overlap", f"{where}, local {local_text(local)}")
                self.assertEqual(stamps(result), [local - before, local - after], where)
                self.assertEqual(result.shift.total_seconds(), size, where)
        edge_before = resolve(local_text(low - 1), zone)
        edge_after = resolve(local_text(high), zone)
        self.assertEqual((edge_before.status, edge_after.status), ("valid", "valid"), where)
        self.assertEqual(stamps(edge_before), [low - 1 - before], where)
        self.assertEqual(stamps(edge_after), [high - after], where)

    def test_every_clock_change_in_every_zone_from_1900_to_2037(self):
        checked = 0
        for key in ZONE_NAMES:
            for instant, before, after in transitions(ZoneInfo(key)):
                self.check(key, instant, before, after)
                checked += 1
        self.assertGreater(checked, 1500)


class TestRandomInvariants(unittest.TestCase):
    def test_random_zone_and_time_pairs(self):
        rng = random.Random(2026)
        for _ in range(3000):
            key = rng.choice(ZONE_NAMES)
            zone = ZoneInfo(key)
            local = EPOCH + timedelta(seconds=rng.randrange(END))
            result = resolve(local.strftime(FORMAT), key)
            with self.subTest(zone=key, local=local):
                if result.status == "gap":
                    self.assertEqual(result.next_valid.replace(tzinfo=None), local + result.shift)
                    for fold in (0, 1):
                        back = local.replace(tzinfo=zone, fold=fold).astimezone(timezone.utc).astimezone(zone)
                        self.assertNotEqual(back.replace(tzinfo=None), local)
                    continue
                self.assertEqual(len(result.utc), 1 if result.status == "valid" else 2)
                for utc in result.utc:
                    self.assertEqual(utc.astimezone(zone).replace(tzinfo=None), local)
                if result.status == "overlap":
                    self.assertEqual(result.utc[1] - result.utc[0], result.shift)


class TestFuzz(unittest.TestCase):
    ALPHABET = "0123456789-: TZ+/.\n\x00\u00e9\uff12\ud800"

    def mutate(self, rng, text):
        for _ in range(rng.randint(1, 3)):
            spot = rng.randrange(len(text) + 1)
            kind = rng.choice("dri")
            if kind == "d":
                text = text[:spot] + text[spot + 1 :]
            elif kind == "r":
                text = text[:spot] + rng.choice(self.ALPHABET) + text[spot + 1 :]
            else:
                text = text[:spot] + rng.choice(self.ALPHABET) + text[spot:]
        return text

    def test_only_input_errors_escape(self):
        rng = random.Random(7)
        for _ in range(4000):
            text = self.mutate(rng, "2026-03-08 02:30:00")
            zone = self.mutate(rng, "America/New_York") if rng.random() < 0.5 else "America/New_York"
            try:
                outcome = resolve(text, zone)
            except InputError:
                continue
            self.assertIsInstance(outcome, Resolution, (text, zone))

    def test_random_garbage_never_crashes(self):
        rng = random.Random(11)
        for _ in range(2000):
            text = "".join(rng.choice(self.ALPHABET) for _ in range(rng.randint(0, 40)))
            with self.assertRaises(InputError):
                resolve(text, "UTC")


if __name__ == "__main__":
    unittest.main()
