# Improvement brainstorm

Scores: impact on the judged score (1 low to 5 high), effort (S under 1 hour, M a few hours), risk (of bugs, bloat or a broken clean checkout). Date: 20 December 2026.

| # | Idea | Impact | Effort | Risk | Decision |
| --- | --- | --- | --- | --- | --- |
| 1 | Sweep test: every clock change in every zone, 1970 to 2037, checked against the zone data | 5 | S | low | Done. Judges see tests that do not copy the code. Found no bug, which is itself evidence. |
| 2 | Seeded random-invariant and fuzz tests | 4 | S | low | Done. Proves "only InputError escapes" for hostile text. |
| 3 | Attendee view (`--also`), with a flag for an attendee's own repeated hour | 4 | M | low | Done. Main answer to the Innovation criterion. |
| 4 | JSON output | 3 | S | low | Done. Easy for judges to script. |
| 5 | Refuse bare abbreviations (`EST`, `CET`) | 3 | S | low | Done. Self-review found that `EST` was accepted, which contradicted the README. |
| 6 | Support Python 3.9, test on 3.9, 3.13, 3.14 | 2 | S | low | Done. System Python on macOS is 3.9. |
| 7 | Exact-output tests for the text report | 2 | S | low | Done. Found a mutation that substring checks missed. |
| 8 | Report the tz database version | 2 | M | medium | Skipped. File location differs per system. Listed under "Not handled". |
| 9 | Batch mode from standard input | 2 | M | medium | Skipped. More surface to harden, little new correctness. |
| 10 | `hypothesis` property tests | 3 | M | medium | Skipped. Needs an install in a clean checkout. The seeded tests give the same coverage. |
| 11 | Lenient date parsing (`1:30 PM`, `03/04/2026`) | 2 | M | high | Skipped. Loose formats are ambiguous. Refusing them is a feature. |
| 12 | City aliases (`London`, `NYC`) | 2 | M | medium | Skipped. Aliases are ambiguous (Portland, Sydney) and need a table. |
| 13 | `--occurrence first/second` to pick a reading | 2 | S | low | Skipped. The tool shows both on purpose. |
| 14 | GitHub Actions workflow | 3 | S | medium | Skipped. I cannot run it before the push, and a red badge costs more than a green one gains. Add after the push only if time allows. |
| 15 | Live screen recording instead of the rendered video | 2 | M | low | Optional. `walkthrough.md` is the script. |

| 16 | Second independent review, then fix its findings | 4 | M | low | Done. See below. |

Chosen: 1 to 7 and 16. Reason: they raise Discipline Mastery and Functionality (60 of 100 points) with evidence a judge can see, and answer Innovation with one small feature. Everything skipped adds surface area or a dependency.

## Strict-judge review (from a fresh clone)

Run: no arguments, empty arguments, extra arguments, `--help`, a leading dash, US date formats, one-digit hours, different cases and spaces in zone names, an `--also` with no value, duplicate attendees, year 9999 with an attendee, odd zones (Casablanca, Troll, Indiana/Knox). No traceback appeared.

Weaknesses found and fixed:
- `EST` and `CET` were accepted while the README said abbreviations were refused. The code now matches the README.
- `--also A B C` swallowed the positional arguments when placed first. `--also` is now repeatable and takes one value.
- Attendee conversion near year 9999 raised an uncaught error. It is now an input error with exit code 2.
- A mutation (`shifted.replace(tzinfo=None)` removed) passed because tests used substring checks. Exact-text tests were added.

## Independent review (second Claude session, fresh clone)

Result: no correctness bug. It compared the tool with its own brute-force oracle over 555 zones, 36,523 clock changes (1890 to 2040) and about 1.39 million cases, with no mismatch. It estimated about 7.9 out of 10 (Functionality 8.5, Discipline Mastery 8.5, Code Quality 7, Innovation 6.5) and ranked the fixes below.

Fixed after the review:
- Old IANA link names (`Singapore`, `Japan`, `GB`, `Cuba`, `Egypt`, `Turkey`, `NZ`) were refused. Now only bare abbreviations (`EST`, `CET` and 9 more) are refused. Tests added.
- Untested README claims: the `UTC-00:01:15` display, error-message truncation, Unicode spaces, duplicate attendees. Tests added. The Windows claim is now worded "could not test".
- The mutation claim had no script behind it. `tools/mutation_check.py` now runs 21 breaks.
- The sweep started at 1970. It now starts at 1900, which adds the old local-mean-time changes (Juneau, Manila and others).
- No comments in `precision.py`. Four "why" comments added (not more: each one explains a rule that is not visible from the code).
- Lines over 120 characters, the nested conditional in `as_dict`, and bare `tuple` types.
- README, walkthrough and video were out of date. Updated, and the video regenerated.

Weaknesses left:
- One-digit hours (`1:30`) and `T`-less or slash dates are refused. Documented.
- The tool does not print the tz database version.
- `--json` errors are plain text on stderr (documented). The independent review also suggested a CI badge and a live recording; both are optional.
- `tests/test_precision.py` mixes unit and command-line tests in one file.
- The demo video is rendered, not a live capture.
- No CI badge.
- Overlap and gap exit with code 1. A script that wants "ambiguous" and "missing" apart must read `--json`.
