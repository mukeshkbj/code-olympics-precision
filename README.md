# Precision: a checker for ambiguous meeting times

**Discipline: Precision** (Code Olympics Winter Championship 2026).

When clocks change, some local times do not exist and some happen twice. "Meet at 01:30 on 1 November in New York" has two valid UTC times. "Meet at 02:30 on 8 March in New York" has none. Precision takes a local time and a place, and tells you which case you have.

## Run it

Requirements: Python 3.10 or later and an IANA time-zone database. Linux and macOS include the database. On Windows, run `pip install tzdata` first. The program has no other dependencies. It was tested on Python 3.13.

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

Input format: `YYYY-MM-DD HH:MM` or `YYYY-MM-DD HH:MM:SS` (24-hour clock, `T` may replace the space) and an IANA zone name such as `Europe/London` (not case sensitive).

Exit codes: `0` the time is valid and has one UTC time. `1` the time is ambiguous or does not exist. `2` the input is invalid (the error goes to stderr).

`./demo.sh` runs the commands shown in the demo video. The video is in [demo/precision-demo.mp4](demo/precision-demo.mp4). It is rendered from the real output of `demo.sh`. It is not a live screen capture.

## Run the tests

One command, from the repository root:

```
python3 -m unittest
```

This runs 33 tests in about 0.05 seconds. The tests use the standard `unittest` module, so nothing needs to be installed.

## Edge cases covered

Each item has a test in [tests/test_precision.py](tests/test_precision.py).

- **Skipped time (DST gap):** New York, London, Berlin, Sydney. The tests check the first and last second of each gap, and the seconds just outside it.
- **Repeated time (DST overlap):** the same four zones, again with exact boundary seconds. The tool returns both UTC times, earliest first.
- **Half-hour clock change:** Lord Howe Island moves its clocks by 30 minutes (a 30-minute gap and a 30-minute overlap).
- **Half-hour and 45-minute offsets:** India (+05:30), Nepal (+05:45), Adelaide (+09:30 and +10:30), Newfoundland (-03:30), Chatham Islands (+12:45 and +13:45, including a 45-minute-offset gap and overlap).
- **A whole day skipped:** Samoa, 30 December 2011.
- **Leap days:** 2024, 2028 and 2000 are accepted. 2026, 2100 and 1900 are rejected. A leap-day time that crosses into 1 March in UTC is converted correctly.
- **Invalid dates and times:** month 0 and 13, day 0, 31 April, 30 February, hour 24 and 25, minute 60, second 60, year 0 and year 10000.
- **Hostile text:** empty and blank input, date without time, other separators, padded or extra spaces, newline and null characters, non-ASCII digits, fractional seconds, `Z` and numeric UTC offsets, AM/PM, a 1,000,000-character time and a 1,000,000-character zone name.
- **Hostile zones:** empty name, misspelled name, path traversal (`../../etc/passwd`), `localtime`, `UTC+5`, null characters.
- **Range limits:** `0001-01-01` and `9999-12-31` times that cannot be converted to UTC give an input error, not a crash.
- **Historical dates:** before standard time existed, the tz database uses local mean time with an offset in seconds (London in 1800 is UTC-00:01:15). The tool shows that offset.
- **Far future:** 2090 uses the zone rule, not a fixed table.
- **Command line:** exit codes, output text, error text on stderr, and a run as a real subprocess.

## Not handled

- Place names such as `London` or `EST`. Only IANA names are accepted. Abbreviations like `EST` are ambiguous, so the tool refuses them.
- Times with an offset in the text (`...+01:00`, `...Z`). The place decides the offset, so a conflicting offset is an error.
- 12-hour clock, other date formats, fractional seconds, leap seconds (`23:59:60`).
- Future rule changes. The answer is only as good as the installed tz database. A government can change its rules with little notice. The tests use zones and years with stable rules.
- A gap has no UTC time. The tool shows the next valid time, which is the requested time moved forward by the size of the gap. This is the same rule Python's `zoneinfo` uses for a skipped time. It is a suggestion, not a fact about what the person meant.
- Batch input. The tool checks one time per run.

## Main decisions

- **Standard library only.** `zoneinfo` carries the tz database and the `fold` rule (PEP 495). Writing my own rules would be less correct.
- **Classify by comparing both readings.** The tool reads the local time with `fold=0` and `fold=1`. Equal UTC offsets mean the time is valid. Different offsets mean a clock change. Converting each reading to UTC and back tells a gap (the time does not survive the round trip) from an overlap (it does).
- **Strict parsing.** A regular expression accepts one format and nothing else. Python's `fromisoformat` accepts many forms and would let odd input through, for example a date with no time.
- **No guessing.** The tool never picks one of two overlap readings for you. It shows both.
- **Errors are input errors.** Bad dates, bad zones and out-of-range values raise one exception type, `InputError`, and the command line turns it into exit code 2.
- **Tests come from hand-computed answers.** The expected UTC times in the tests come from reading the clock-change rules, not from running the code. Breaking the code on purpose (swapping `fold`, dropping the padding strip, making the separator optional, changing the zero-shift check) makes tests fail.

## How AI tools were used

Claude Code (model Claude Sonnet 5.5) wrote the code in `precision.py`, the tests, this README and the demo video renderer, working in a local git repository. The project idea, the discipline and the scope were chosen by the team before the build. Claude produced the first draft of every file. It ran the tests itself and checked its own tests by breaking the code on purpose. Commits written with Claude's help carry a `Co-Authored-By: Claude` line.

The video was rendered by a script (Python with Pillow and ffmpeg) from the output of `demo.sh`. That script is not part of this repository.
