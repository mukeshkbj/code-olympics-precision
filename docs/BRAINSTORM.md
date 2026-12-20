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

## Round 2: a feature that is useful and provable (Innovation)

Innovation was the weakest score (about 6.5 out of 10 in the independent review). Scores: appeal to judges, real usefulness (1 low to 5 high), effort (S, M, L), risk to correctness.

| # | Idea | Appeal | Useful | Effort | Risk | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Weekly drift report (weeks where an attendee's local time shifts because zones change clocks on different dates) | 5 | 5 | M | low: an independent oracle can check every output | Done (`--weekly`) |
| 2 | `.ics` checker (flag events in a skipped or repeated hour) | 4 | 4 | L | high: `VTIMEZONE`, `RRULE`, line folding and exceptions make it hard to prove correct | Skipped |
| 3 | Fair-window finder (N zones, working hours, next K weeks) | 4 | 4 | M | medium: "fair" is a policy choice, so tests can only check the policy | Skipped. Possible next step on top of #1 |
| 4 | "Explain" output (which transition, tz database version) | 3 | 3 | M | medium: needs a bisect and the tz version is not portable | Skipped |
| 5 | Daily, monthly and "every second Tuesday" series | 2 | 3 | M | medium: month-end and week-of-month rules grow fast | Skipped |
| 6 | Nearest safe times either side of a gap or overlap | 3 | 3 | S | low | Skipped: the gap already shows the next valid time |
| 7 | Zone abbreviations in the output (EDT, BST) | 2 | 3 | S | medium: names vary by tz database and some zones give numbers | Skipped |
| 8 | Calendar link generator (Google, Outlook) | 2 | 2 | S | high: cannot be tested here | Skipped |
| 9 | Web page | 3 | 3 | L | off lane, and not provable the same way | Skipped |
| 10 | Batch mode from a file | 2 | 3 | M | medium | Skipped |

Chosen: #1 only. The brief says ten half-built features lose to four finished ones, and the lane rewards correctness that can be proved. The drift report needs only what the program already computes (the meeting instant and the attendee's local time), so it adds one idea and no dependency.

How it is checked:
- Hand-computed series for the stand-up example (London, Kolkata, Sydney), a meeting inside a skipped hour, a meeting inside a repeated hour, and an attendee whose own clock repeats.
- An independent oracle in the test file. It finds the meeting instant with its own search over UTC offsets, and it applies the RFC 5545 rule itself. It agrees on 150 random zone pairs and 250 series built around real clock changes.
- 11 new mutants (wrong repeat, wrong week step, lost day offset, wrong shift sign and others). All are caught.

Estimated effect on the review scores (my estimate, not a measurement): Innovation from about 6.5 to about 7.5 to 8, because the feature is both unusual and checkable. Other scores should not move.

## Round 3: independent re-review of the weekly report

A second independent review (commit d67bdad) scored about 8.2 out of 10: Functionality 8.5, Discipline 8.8, Code quality 7.0, Innovation 8.0. It found 0 mismatches in 1,695 series against its own oracle and no crash on hostile input. Findings and fixes:

| Finding | Fix |
| --- | --- |
| A period row showed one UTC offset for the whole period (New York 09:00 with a Chicago attendee) | Periods now split on a change of UTC offset. A test covers New York to Chicago |
| The header said "1 meetings" | Singular and plural header. A test covers `--weekly 1` |
| The weekly exit code was undocumented | Exit code is 1 if any meeting is in a skipped or repeated hour of the organiser's clock. Documented and tested |
| The 520 cap had no boundary test; `5_0` and Arabic-Indic digits were accepted; bad input was echoed in full; the `+Nd` marker had no legend | Boundary tests at 520 and 521. ASCII digits only. Echo cut to 40 characters. Legend line added |
| 7 weekly mutants survived | Tests added. The mutation script has 43 mutants and 42 are killed. The 43rd is equivalent to the original |
| One 330-line module, few type annotations | Split into the `tzcheck` package (core, weekly, render, cli). Functions are typed. `precision.py` is a 6-line entry point |
| `progress.md` time was wrong, `demo.sh` and README used different weekly commands | Fixed. Both use the New York and London command |
