# Judging and prizes

Sources: the [brief](https://codeolympics.com/winter-2026/brief/), the [event page](https://codeolympics.com/winter-2026/), and [Hackathon Raptors judging](https://www.raptors.dev/judges). Read on 20 December 2026.

## Criteria

The event page lists four criteria. The final score is the weighted average across the judges who reviewed the project.

| Criterion | Weight | What judges look for | How this entry answers |
| --- | --- | --- | --- |
| Functionality | 30 | It works, core features behave, bad input does not crash it, a judge can run it from the README. | One command to run, one to test. Every bad input gives a clear error and exit code 2. |
| Discipline Mastery (Precision) | 30 | Correctness under hostile input. Edge-case test coverage. | 78 tests. A sweep of about 38,000 real clock changes from 1900 to 2037, a second independent oracle for the weekly report, and a mutation script (43 breaks). Seeded fuzz and random tests. Named edge cases and named gaps in the README. |
| Code Quality | 20 | Readable structure, sensible names, comments explain why. | A small `tzcheck` package (core, weekly, render, cli) behind a 6-line `precision.py`, typed functions, no dependencies, a few comments that say why. Tests are tables of named cases. |
| Innovation | 20 | An approach judges did not expect, or a familiar problem solved better. | The weekly drift report: for a recurring meeting it lists the exact weeks an attendee's local time shifts because two zones change clocks on different dates (the New York and London stand-up that moves for three weeks every spring). Also both UTC readings of a repeated hour, the attendee view with repeated-hour flags, and tests that check the program against the zone data itself. |

Weight conflict: the Raptors judges page gives different weights for Code Olympics (functionality 40, constraint mastery 30, code quality 20, innovation 10). It does not say which edition. The brief itself publishes no weights; the 30/30/20/20 weights come from the event page, which is the source for this edition. The independent review also used 30/30/20/20. The plan works under both: the top two criteria are covered first. Ask on the event Discord if the exact weights matter.

Judges score on a five-point scale. Each judge works alone and never sees other scores. Every team gets written comments.

## What judges do in the Precision lane

From the brief and the event page:

1. Open a clean checkout of the public repository.
2. Run the one test command from the README.
3. Read the tests.
4. Feed the program their own inputs: empty, malformed, huge, ambiguous.

The event page says what loses: happy-path-only tests, tests that match whatever the code prints, and README claims with no test behind them.

Raptors judges handle a batch of about 10 to 12 projects over about 10 days and spend 1 to 2 hours on the batch. That is a few minutes per project (this is the general Raptors process, not a statement about this event). So the README top, the first command and its output must work at once.

| Judge action | Where this entry covers it |
| --- | --- |
| Clean checkout, one command | `python3 -m unittest`, about 5 seconds, no install. Checked from a fresh clone on Python 3.9, 3.13 and 3.14. |
| Read the tests | `tests/test_precision.py` (named cases), `tests/test_properties.py` (sweep, random, fuzz). Expected values come from the clock-change rules, not from the program. |
| Empty input | Empty and blank time and zone give exit 2. Missing arguments give exit 2. |
| Malformed input | Wrong dates, wrong formats, offsets in the text, abbreviations, null characters, Unicode digits. |
| Huge input | 1,000,000-character time and zone name. 100,000-character arguments through a real subprocess. Years 1 and 9999. |
| Ambiguous input | The core feature: repeated and skipped times. Ambiguous formats and abbreviations are refused on purpose. |
| README claims | Each covered edge case names a test. Each gap is listed under "Not handled". |

## Prizes

| Prize | Amount | Note |
| --- | --- | --- |
| Overall champion | $800 | The highest score across all four lanes. Also gold in its own lane. |
| Lane gold (Precision) | $300 | One winner per lane. The champion takes both: $1,100 in total. |
| Silver and bronze in each lane | none | Digital medal and certificate. |
| Every team that submits | none | Certificate of participation. |
| Every project | none | Scores and written comments from several judges. |

- The pool is $2,000: $800 plus four lane golds of $300.
- There is no solo prize and no special prize. Solo entrants compete in the same pool.
- Payment: by 22 January 2027, after an identity check (legal name and payment details). USD by bank transfer or USDT. Paid to individuals, never to companies. No country is excluded.
- Under 18: may win. A parent or guardian confirms consent by email and receives the prize.
- Results: 8 January 2027, with score breakdowns.

## Where the points are won

- No lane is easier. The overall champion needs the top score across all lanes, so a Precision entry needs strong Functionality and Innovation too, not tests alone.
- The brief names the lane's own risk: claims with no test. Every claim in the README has a test or is listed as not handled.
- Innovation is the weakest area for a familiar problem. The weekly drift report is the answer: it solves a problem people meet every March and October, and calendars hide it. Its output is provable, because an independent oracle checks it.
