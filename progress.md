# Progress

Last updated: Sun 20 Dec 2026, about 10:15 UTC.

## Done
- New feature `--weekly N`, the recurring-meeting drift report (README front section, demo video scene 4).
- `precision.py` (6-line entry point) and the `tzcheck/` package (core, weekly, render, cli; standard library only): parse, classify (valid, gap, overlap), both UTC readings for a repeat, attendee view (`--also`, repeatable, deduplicated), `--json`, exit codes 0/1/2.
- 78 tests, `python3 -m unittest`, about 6 seconds. Evidence: `Ran 78 tests ... OK` on Python 3.9, 3.13 and 3.14, from a fresh clone of the GitHub repository.
  - `tests/test_precision.py`: named zones, boundaries, leap days, odd offsets, legacy names, hostile input, command line.
  - `tests/test_weekly.py`: hand-checked weekly series, and an independent oracle (150 random pairs, 250 series around real clock changes).
  - `tests/test_properties.py`: sweep of every clock change 1900 to 2037 in 586 zones (38,180 on this machine), 3,000 seeded random pairs, 6,000 fuzz strings.
- `tools/mutation_check.py`: 43 deliberate breaks, 42 killed, 1 equivalent to the original (about 5 minutes).
- Two reviews: my own strict-judge pass, and a separate Claude session that found no correctness bug. All findings fixed or listed (see `docs/BRAINSTORM.md`).
- `README.md`, `docs/JUDGING.md`, `docs/BRAINSTORM.md`, `walkthrough.md` match the final code.
- `docs/SUBMISSION_DRAFT.md`: answers for both Tally forms. Local only, listed in `.gitignore`.
- Demo video (75 s) regenerated from the final `demo.sh`, frames checked. Commit email is the GitHub noreply address on every commit.
- Public repository: https://github.com/mukeshkbj/code-olympics-precision (`main` pushed).
- Registration form submitted by the entrant (solo).

## Remaining (needs the user)
- Read the code so one person can explain every part (guide at the end of `docs/SUBMISSION_DRAFT.md`).
- The entrant's OK, then submit the final form (form 2) by Mon 21 Dec 16:00 UTC. Hard deadline 18:00 UTC. The answers are drafted in `docs/SUBMISSION_DRAFT.md` (local file).
- After the entrant has read the code: add the README sentence that one member can explain all of it.
- Open the repository and the video link in a private window.
- Optional: a live screen recording; a CI workflow after the push.

## Commands
Rewrite author and committer on all commits, keeping commit times (already run; the repo now has only noreply addresses):

```
FILTER_BRANCH_SQUELCH_WARNING=1 git filter-branch -f --env-filter 'export GIT_AUTHOR_NAME="Mukesh Agrawal" GIT_COMMITTER_NAME="Mukesh Agrawal" GIT_AUTHOR_EMAIL="<address>" GIT_COMMITTER_EMAIL="<address>"' -- --all
```
