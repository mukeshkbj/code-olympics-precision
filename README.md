# Precision: a checker for ambiguous meeting times

**Discipline: Precision** (Code Olympics Winter Championship 2026). One person entered this project.

When clocks change, some local times do not exist and some happen twice. "Meet at 01:30 on 1 November in New York" has two valid UTC times. "Meet at 02:30 on 8 March in New York" has none. Precision takes a local time and a place, and tells you which case you have. It can also show what each attendee in other zones sees.

## Run it

Requirements: Python 3.9 or later and an IANA time-zone database. Linux and macOS include the database. On Windows, run `pip install tzdata` first. The program has no other dependencies. The tests pass on Python 3.9, 3.13 and 3.14 (macOS).

```
python3 precision.py "2026-11-01 01:30" America/New_York
```

```
2026-11-01 01:30:00 in America/New_York: AMBIGUOUS, repeated time (clocks go back 1h)
  first  occurrence: 2026-11-01T05:30:00Z  (UTC-04:00)
  second occurrence: 2026-11-01T06:30:00Z  (UTC-05:00)
```

```
python3 precision.py "2026-03-08 02:30" America/New_York
```

```
2026-03-08 02:30:00 in America/New_York: DOES NOT EXIST, skipped time (clocks go forward 1h)
  next valid time: 2026-03-08 03:30:00  2026-03-08T07:30:00Z  (UTC-04:00)
```

Add `--also ZONE` (repeat it for more people) to see the same moment for each attendee. For a repeated hour, the tool shows both readings. It also flags an attendee whose own local time happens twice.

```
python3 precision.py "2026-10-25 00:30" UTC --also Europe/London --also America/New_York
```

```
2026-10-25 00:30:00 in UTC: valid
  UTC 2026-10-25T00:30:00Z  (UTC+00:00)
  attendees (2026-10-25T00:30:00Z):
    Europe/London     2026-10-25 01:30:00  (UTC+01:00)  [this local time happens twice; this is the first one]
    America/New_York  2026-10-24 20:30:00  (UTC-04:00)
```

Add `--json` for machine-readable output (keys: `local`, `zone`, `status`, `shift_seconds`, `utc`, `offsets`, `next_valid`, `attendees`).

Input: `YYYY-MM-DD HH:MM` or `YYYY-MM-DD HH:MM:SS` (24-hour clock, `T` may replace the space) and an IANA `Region/City` zone name such as `Europe/London` (not case sensitive). `UTC` and `GMT` also work.

Exit codes: `0` the time is valid and has one UTC time. `1` the time is ambiguous or does not exist. `2` the input is invalid (the error goes to stderr).

`./demo.sh` runs the commands shown in the demo video. The video is [demo/precision-demo.mp4](demo/precision-demo.mp4). It is rendered from the real output of `demo.sh`. It is not a live screen capture.

## Run the tests

One command, from the repository root:

```
python3 -m unittest
```

This runs 50 tests in about 3 seconds. The tests use the standard `unittest` module, so nothing needs to be installed.

## Edge cases covered

Each item has a test in [tests/](tests/).

- **Every clock change in every zone.** The sweep test finds each offset change from 1970 to 2037 in each of 555 zones (about 27,000 changes on the machine that built this), using only the zone's UTC-to-local data. For each change it checks the first, middle and last second of the skipped or repeated time, and the seconds just outside it. The expected answers come from the change itself, not from this program's logic. Sizes seen include 15, 30, 45 and 90 minutes, and 24 hours.
- **Skipped time (DST gap)** and **repeated time (DST overlap)** by name: New York, London, Berlin, Sydney, and Dublin (which has negative DST). Exact boundary seconds are checked. Both UTC times are returned for a repeat, earliest first.
- **Half-hour clock change:** Lord Howe Island moves its clocks by 30 minutes.
- **Half-hour and 45-minute offsets:** India (+05:30), Nepal (+05:45), Adelaide (+09:30 and +10:30), Newfoundland (-03:30), Chatham Islands (+12:45 and +13:45, including a 45-minute-offset gap and overlap).
- **A whole day skipped:** Samoa, 30 December 2011.
- **Leap days:** 2024, 2028 and 2000 are accepted. 2026, 2100 and 1900 are rejected. A leap-day time that crosses into 1 March in UTC is converted correctly.
- **Invalid dates and times:** month 0 and 13, day 0, 31 April, 30 February, hour 24 and 25, minute 60, second 60, year 0 and year 10000.
- **Hostile text:** empty and blank input, date without time, other separators, extra spaces inside the text, newline and null characters, non-ASCII digits, fractional seconds, `Z` and numeric UTC offsets, AM/PM, a 1,000,000-character time and a 1,000,000-character zone name. A seeded fuzz test (6,000 mutated and random strings) checks that only the documented input error ever comes out. A subprocess test checks that Unicode and 100,000-character arguments give exit code 2 and no traceback.
- **Hostile zones:** empty name, misspelled name, path traversal (`../../etc/passwd`), `localtime`, `UTC+5`, null characters, and bare abbreviations (`EST`, `PST`, `IST`, `CET`, `EST5EDT`).
- **Range limits:** times near year 1 or 9999 that cannot be converted to UTC (for the main zone or for an attendee) give an input error, not a crash.
- **Random invariants:** 3,000 seeded random zone and time pairs. A valid or repeated time must convert back to the same local time. A skipped time must not.
- **Historical dates:** before standard time, the tz database uses local mean time with an offset in seconds (London in 1800 is UTC-00:01:15). The tool shows that offset.
- **Command line:** exit codes, text and JSON output, attendee output, option order, error text on stderr.

## Not handled

- Place names such as `London`, and abbreviations such as `EST`, `PST` or `IST`. Abbreviations are ambiguous (`IST` is India, Ireland and Israel), so the tool refuses them. Use `Region/City` names.
- Input formats other than ISO order with a 24-hour clock. `03/04/2026`, `1:30 PM` and `2026-3-8` are refused on purpose, because loose formats are themselves ambiguous.
- Times with an offset in the text (`...+01:00`, `...Z`). The place decides the offset, so a conflicting offset is an error.
- Fractional seconds and leap seconds (`23:59:60`).
- Future rule changes. The answer is only as good as the installed tz database, and the tool does not print its version. A government can change its rules with little notice. The named-zone tests use zones and years with stable rules. The sweep test holds for any tz database version.
- A gap has no UTC time. The tool shows the next valid time, which is the requested time moved forward by the size of the gap. This is the same rule Python's `zoneinfo` uses for a skipped time. It is a suggestion, not a fact about what the person meant.
- Batch input. The tool checks one time per run.

## Main decisions

- **Standard library only.** `zoneinfo` carries the tz database and the `fold` rule (PEP 495). Writing my own rules would be less correct, and a dependency would make a clean checkout harder to run.
- **Classify by comparing both readings.** The tool reads the local time with `fold=0` and `fold=1`. Equal UTC offsets mean the time is valid. Different offsets mean a clock change. Converting each reading to UTC and back tells a gap (the time does not survive the round trip) from an overlap (it does).
- **Test against the data, not against the code.** The sweep test finds clock changes by scanning UTC instants, which is a different path from the `fold` path the program uses. Named-zone tests use answers computed by hand from the clock-change rules.
- **Strict parsing.** A regular expression accepts one format. Python's `fromisoformat` accepts many forms and would let odd input through, for example a date with no time.
- **No guessing.** The tool never picks one of two overlap readings for you. It shows both.
- **Errors are input errors.** Bad dates, bad zones and out-of-range values raise one exception type, `InputError`, and the command line turns it into exit code 2.
- **Attendees are a view, not a scheduler.** `--also` converts the resolved moment into other zones and flags repeated local times. It does not search for a good meeting time.
- **No hypothesis, no CI file.** The seeded random tests give the same coverage with no install step. A workflow file I could not run here would add risk.
- **Mutation checks.** I broke the code on purpose in 15 ways (swapping `fold`, shifting the gap size, reversing the overlap order, dropping the padding strip, making the separator optional, changing exit codes and others). 14 changes made tests fail. The 15th (`any` for `all` in the overlap check) behaves the same as the original code, so no test can tell them apart.

## How AI tools were used

Claude Code (model Claude Sonnet 5.5) wrote the code in `precision.py`, the tests, the docs, this README and the demo video renderer, working in a local git repository. The idea, the discipline and the scope were chosen by the entrant before the build. Claude wrote the first draft of every file, ran the tests, checked its own tests by breaking the code on purpose, and reviewed the program as a strict judge would (see `docs/BRAINSTORM.md`). Commits written with Claude's help carry a `Co-Authored-By: Claude` line.

The video was rendered by a script (Python with Pillow and ffmpeg) from the output of `demo.sh`. That script is not part of this repository.
