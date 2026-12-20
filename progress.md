# Progress

Last updated: Sun 20 Dec 2026, about 10:00 UTC.

## Done
- `precision.py` (174 lines, standard library): parse, classify (valid, gap, overlap), both UTC readings for a repeat, attendee view (`--also`), `--json`, exit codes 0/1/2.
- 50 tests, `python3 -m unittest`, about 3 seconds. Evidence: `Ran 50 tests ... OK` on Python 3.9, 3.13 and 3.14.
  - `tests/test_precision.py`: named zones, boundaries, leap days, odd offsets, hostile input, command line.
  - `tests/test_properties.py`: sweep of every clock change 1970 to 2037 in 555 zones (27,412 on this machine), 3,000 seeded random pairs, 6,000 fuzz strings.
- Mutation check: 15 deliberate breaks. 14 fail the tests. 1 is equivalent to the original (`any` for `all`).
- Self-review as a strict judge from a fresh clone. Four weaknesses fixed (see `docs/BRAINSTORM.md`).
- `README.md` rewritten: discipline, run, test command, edge cases covered, not handled, decisions, AI use.
- `docs/JUDGING.md` (criteria, prizes, judge actions), `docs/BRAINSTORM.md` (15 ideas scored, 7 done).
- `docs/SUBMISSION_DRAFT.md`: answers for both Tally forms. Local only, listed in `.gitignore`.
- Demo video regenerated (63 s) with the attendee scene. `demo.sh`, `walkthrough.md` updated.
- Commit email set to the GitHub noreply address. History rewritten with the command below.

## Remaining (needs the user)
- Read the code so one person can explain every part (guide at the end of `docs/SUBMISSION_DRAFT.md`).
- OK to create the public repository, push, and run the fresh-clone check from the public URL.
- Register (form 1), then submit (form 2), by Mon 21 Dec 16:00 UTC. Hard deadline 18:00 UTC.
- Optional: a live screen recording; a CI workflow after the push.

## Commands
Rewrite author and committer, keeping commit times:

```
FILTER_BRANCH_SQUELCH_WARNING=1 git filter-branch -f --env-filter 'export GIT_AUTHOR_NAME="Mukesh Agrawal" GIT_COMMITTER_NAME="Mukesh Agrawal" GIT_AUTHOR_EMAIL="<address>" GIT_COMMITTER_EMAIL="<address>"' -- --all
```
