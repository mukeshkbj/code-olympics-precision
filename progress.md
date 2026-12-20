# Progress

Last updated: Sun 20 Dec 2026, about 10:00 UTC.

## Done
- `precision.py` (standard library only): parse, classify (valid, gap, overlap), both UTC readings for a repeat, attendee view (`--also`, repeatable, deduplicated), `--json`, exit codes 0/1/2.
- 53 tests, `python3 -m unittest`, about 4 seconds. Evidence: `Ran 53 tests ... OK` on Python 3.9, 3.13 and 3.14.
  - `tests/test_precision.py`: named zones, boundaries, leap days, odd offsets, legacy names, hostile input, command line.
  - `tests/test_properties.py`: sweep of every clock change 1900 to 2037 in 586 zones (38,180 on this machine), 3,000 seeded random pairs, 6,000 fuzz strings.
- `tools/mutation_check.py`: 21 deliberate breaks, 20 killed, 1 equivalent to the original.
- Two reviews: my own strict-judge pass, and a separate Claude session that found no correctness bug. All findings fixed or listed (see `docs/BRAINSTORM.md`).
- `README.md`, `docs/JUDGING.md`, `docs/BRAINSTORM.md`, `walkthrough.md` match the final code.
- `docs/SUBMISSION_DRAFT.md`: answers for both Tally forms. Local only, listed in `.gitignore`.
- Demo video regenerated from the final `demo.sh`. Commit email is the GitHub noreply address on every commit.
- Public repository: https://github.com/mukeshkbj/code-olympics-precision (`main` pushed). A fresh clone from GitHub passes 53 tests.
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
