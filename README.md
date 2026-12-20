# Precision: a checker for ambiguous meeting times

**Discipline: Precision** (Code Olympics Winter Championship 2026). One person entered this project.

When clocks change, some local times do not exist and some happen twice. "Meet at 01:30 on 1 November in New York" has two valid UTC times. "Meet at 02:30 on 8 March in New York" has none. Precision takes a local time and a place, and tells you which case you have. It can also show what each attendee in other zones sees. Its main feature is the **weekly drift report**: for a recurring meeting, it lists the exact weeks when an attendee's local time shifts.

## The weekly drift report

Your team in New York has a weekly stand-up at 09:00. Your colleagues in London see it at 14:00 for most of the year. But the US and the UK change their clocks on different dates, so for a few weeks every spring and autumn the London time is 13:00. A calendar shows the series as one line and hides this. Precision lists the weeks:

```
python3 precision.py "2026-03-02 09:00" America/New_York --also Europe/London --weekly 40
```

```
2026-03-02 09:00:00 in America/New_York: valid
  UTC 2026-03-02T14:00:00Z  (UTC-05:00)
Weekly from 2026-03-02 09:00:00 in America/New_York: 40 meetings, last on 2026-11-30
The organiser's own clock (America/New_York) has no skipped or repeated meeting times.
Europe/London
  2026-03-02 .. 2026-03-02    1 meeting  14:00  (UTC+00:00)
  2026-03-09 .. 2026-03-23   3 meetings  13:00  (UTC+00:00)   shift -1h
  2026-03-30 .. 2026-10-19  30 meetings  14:00  (UTC+01:00)   shift +1h
  2026-10-26 .. 2026-10-26    1 meeting  13:00  (UTC+00:00)   shift -1h
  2026-11-02 .. 2026-11-30   5 meetings  14:00  (UTC+00:00)   shift +1h
```

Read it as: London sees 14:00, then 13:00 for three meetings (9, 16 and 23 March, after the US changes but before the UK does), then 14:00 again. It also shows the one week in October (26 October) when the UK has changed back and the US has not. A zone with no daylight time, such as Asia/Kolkata, moves with New York only.

The report also covers these cases:

- The organiser's own meeting falls in a skipped or repeated hour on some week (for example 02:30 on the Sunday the US clocks go forward). Calendars follow RFC 5545: a skipped time runs one hour later, using the offset before the gap, and a repeated time means the first occurrence. The report names those weeks and what really happens.
- An attendee is on another calendar day from the organiser. The time gets a `+1d` or `-1d` marker.
- An attendee's own local time happens twice on a meeting day. The report adds a note.

The series keeps the same local wall-clock time each week in the organiser's zone, which is how calendars store a recurring event. `--weekly N` takes 1 to 520 meetings, written as plain digits. A period whose clock time stays the same but whose UTC offset changes (New York to Chicago, one week apart) is split too, and marked `same clock time, new UTC offset`. The exit code is `1` if any meeting in the series falls in a skipped or repeated hour of the organiser's clock, and `0` otherwise. A drift on an attendee's clock alone does not change the exit code.

## Run it

Requirements: Python 3.9 or later and an IANA time-zone database. Linux and macOS include the database. On Windows the database is missing by default, so run `pip install tzdata` first (I could not test on Windows). The program has no other dependencies. The tests pass on Python 3.9, 3.13 and 3.14 (macOS).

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

Duplicate zones are shown once. Add `--weekly N` for the drift report above. Add `--json` for machine-readable output (keys: `local`, `zone`, `status`, `shift_seconds`, `utc`, `offsets`, `next_valid`, `attendees`, `weekly`). Errors are always plain text on stderr, also with `--json`.

Input: `YYYY-MM-DD HH:MM` or `YYYY-MM-DD HH:MM:SS` (24-hour clock, `T` may replace the space) and an IANA zone name such as `Europe/London` (not case sensitive). Old link names such as `Japan`, `GB` and `US/Eastern` work. Bare abbreviations such as `EST` or `CET` are refused (see "Not handled"). Only ASCII spaces, tabs and line breaks around the time or zone are ignored.

Exit codes: `0` the time is valid and has one UTC time. `1` the time is ambiguous or does not exist (use `--json` and read `status` to tell them apart). `2` the input is invalid (the error goes to stderr).

`./demo.sh` runs the commands shown in the demo video. The video is [demo/precision-demo.mp4](demo/precision-demo.mp4). It is rendered from the real output of `demo.sh`. It is not a live screen capture.

## Run the tests

One command, from the repository root:

```
python3 -m unittest
```

This runs 78 tests in about 6 seconds. The tests use the standard `unittest` module, so nothing needs to be installed.

## Edge cases covered

Each item has a test in [tests/](tests/).

- **Every clock change in every zone.** The sweep test finds each offset change from 1900 to 2037 in each of 586 zones (about 38,000 changes on the machine that built this). It scans UTC instants in the zone data (`zoneinfo`), which is a different path from the one the program uses. For each change it checks the first, middle and last second of the skipped or repeated time, and the seconds just outside it. The expected answers are worked out from the offsets before and after the change, not from this program's logic (they are computed, not typed in by hand). Sizes run from a few seconds (old local mean time changes) to 24 hours, with 30-minute and 45-minute changes between.
- **Weekly series, checked two ways.** Hand-computed series (New York with London, Kolkata and Sydney attendees, Lord Howe with a Kathmandu attendee, a meeting inside a skipped hour, a meeting inside a repeated hour, an attendee whose own clock repeats). An independent oracle (written in the test file, using only UTC offsets, with its own search for the meeting instant) agrees with the program on 150 random zone pairs and on 250 series built around real clock changes (the test requires more than 30 of them to put a meeting in a skipped or repeated hour). Meeting counts 0, -1, 521 and 10^9 are refused. A series that runs past year 9999 is an input error.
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

- City names such as `London`, and abbreviations such as `EST`, `PST` or `IST`. Abbreviations are ambiguous (`IST` is India, Ireland and Israel), so the tool refuses them. The old IANA names `EST`, `MST`, `HST`, `CET`, `EET`, `WET`, `MET`, `EST5EDT`, `CST6CDT`, `MST7MDT` and `PST8PDT` are refused for the same reason, because they do not follow the daylight time rules people expect. Other legacy IANA names work.
- Input formats other than ISO order with a 24-hour clock. `03/04/2026`, `1:30 PM` and `2026-3-8` are refused on purpose, because loose formats are themselves ambiguous.
- Times with an offset in the text (`...+01:00`, `...Z`). The place decides the offset, so a conflicting offset is an error.
- Fractional seconds and leap seconds (`23:59:60`).
- Future rule changes. The answer is only as good as the installed tz database, and the tool does not print its version. A government can change its rules with little notice. The named-zone tests use zones and years with stable rules. The sweep test holds for any tz database version.
- A gap has no UTC time. The tool shows the next valid time, which is the requested time moved forward by the size of the gap. This is the same rule Python's `zoneinfo` uses for a skipped time. It is a suggestion, not a fact about what the person meant.
- Batch input. The tool checks one time per run.
- Recurrences other than weekly (daily, monthly, "every second Tuesday"), iCalendar (`.ics`) files and exceptions to a series. A series is the same local time every 7 days.
- Working hours. The drift report does not say whether a time is a good one for an attendee.
- Calendar apps differ in how they treat a meeting inside a skipped or repeated hour. The report follows RFC 5545 and says so.

## Main decisions

- **Standard library only.** `zoneinfo` carries the tz database and the `fold` rule (PEP 495). Writing my own rules would be less correct, and a dependency would make a clean checkout harder to run.
- **Classify by comparing both readings.** The tool reads the local time with `fold=0` and `fold=1`. Equal UTC offsets mean the time is valid. Different offsets mean a clock change. Converting each reading to UTC and back tells a gap (the time does not survive the round trip) from an overlap (it does).
- **Test against the data, not against the code.** The sweep test finds clock changes by scanning UTC instants, which is a different path from the `fold` path the program uses. Named-zone tests use answers computed by hand from the clock-change rules.
- **Strict parsing.** A regular expression accepts one format, and only ASCII padding is trimmed. Python's `fromisoformat` accepts many forms and would let odd input through, for example a date with no time.
- **No guessing.** The tool never picks one of two overlap readings for you. It shows both.
- **Errors are input errors.** Bad dates, bad zones and out-of-range values raise one exception type, `InputError`, and the command line turns it into exit code 2.
- **Drift is found by comparing wall-clock times.** For each meeting the program finds the instant (RFC 5545 rules), converts it to each attendee's zone, and groups neighbouring weeks with the same local time and the same day offset. A period boundary is a real change in what the attendee sees.
- **Attendees are a view, not a scheduler.** `--also` converts the resolved moment into other zones and flags repeated local times. It does not search for a good meeting time.
- **No hypothesis, no CI file.** The seeded random tests give the same coverage with no install step. A workflow file I could not run here would add risk.
- **Mutation checks.** `python3 tools/mutation_check.py` (about 5 minutes) copies the code, applies 43 deliberate breaks one at a time (swapping `fold`, shifting the gap size, reversing the overlap order, dropping the padding strip, making the separator optional, changing exit codes and others) and runs the tests on each. 42 breaks make tests fail. The 43rd (`any` for `all` in the overlap check) behaves the same as the original code, so no test can tell them apart.

## How AI tools were used

Claude Code (model Claude Sonnet 5.5) wrote the code in `precision.py` and the `tzcheck/` package, the tests, the docs, this README and the demo video renderer, working in a local git repository. The idea, the discipline and the scope were chosen by the entrant before the build. Claude wrote the first draft of every file, ran the tests, checked its own tests by breaking the code on purpose, and reviewed the program as a strict judge would (see `docs/BRAINSTORM.md`). A second, separate Claude session then reviewed the repository from a fresh clone against the brief. It found no correctness bug, and its findings are fixed or listed under "Not handled". Commits written with Claude's help carry a `Co-Authored-By: Claude` line.

The video was rendered by a script (Python with Pillow and ffmpeg) from the output of `demo.sh`. That script is not part of this repository.
