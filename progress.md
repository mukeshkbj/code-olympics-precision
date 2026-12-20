# Progress

Last updated: Sun 20 Dec 2026, 08:40 UTC.

## Done
- Core checker `precision.py`: parse, classify (valid, gap, overlap), CLI, exit codes. Standard library only.
- 33 tests in `tests/test_precision.py`: gaps, overlaps, leap days, half-hour and 45-minute offsets, hostile input, CLI.
- One test command: `python3 -m unittest`. Evidence: `Ran 33 tests ... OK`.
- Mutation check: 7 deliberate code breaks run against the tests. 5 caused failures. 2 survived (a missing test for separator and padding), so 2 tests were added and both now fail on those breaks. 1 break (`all` to `any`) behaves the same as the original, so no test can tell them apart.
- `README.md`: discipline, run, tests, edge cases covered, not handled, decisions, AI use.
- `demo.sh`, `demo/precision-demo.mp4` (55 s, rendered from real `demo.sh` output), `walkthrough.md`.

## Remaining
- A team member reads the code and can explain every part (brief rule: one member must explain all code).
- Fresh-clone test from the public URL (a local clone already passes: 33 tests OK, `demo.sh` runs).
- Optional live screen recording to replace the rendered video.
- Register every team member (Tally form). Create the public GitHub repository. Push. Submit.

## Deadline
Official: Mon 21 Dec 2026, 18:00 UTC. Plan: submit by 16:00 UTC.
