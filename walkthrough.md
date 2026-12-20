# Walkthrough script (about 3 minutes)

Run from the repository root. Each step has the command and the words to say.

1. Intro. Say: "Precision checks a local meeting time. Some local times do not exist and some happen twice, when clocks change. This tool tells you which."
2. `python3 precision.py "2026-07-01 12:00" America/New_York`. Say: "A normal time has one UTC answer."
3. `python3 precision.py "2026-11-01 01:30" America/New_York`. Say: "Clocks go back. 01:30 happens twice, so the tool shows both UTC times, earliest first."
4. `python3 precision.py "2026-03-08 02:30" America/New_York`. Say: "Clocks go forward. 02:30 never happens. The tool says so and shows the next valid time."
5. `python3 precision.py "2026-03-02 09:00" America/New_York --also Europe/London --also Asia/Kolkata --weekly 40`. Say: "The main feature. A weekly 09:00 New York stand-up. London sees 14:00, but 13:00 for three weeks in March and one week in October, because the US and the UK change clocks on different dates. A calendar hides this. Precision lists the exact weeks."
5b. `python3 precision.py "2026-11-01 01:30" America/New_York --also Europe/London --also Asia/Kolkata`. Say: "For a meeting, the tool shows what each attendee sees, for both readings of the repeated hour."
6. `python3 precision.py "2026-10-04 02:15" Australia/Lord_Howe`. Say: "Not every change is one hour. Lord Howe Island moves 30 minutes."
7. `python3 precision.py "2026-06-15 12:00" Asia/Kathmandu`. Say: "A 45-minute offset works too."
8. `python3 precision.py "2026-02-29 12:00" Europe/London`. Say: "Bad input is refused with a clear error and exit code 2."
9. `python3 precision.py "2011-12-30 12:00" Pacific/Apia`. Say: "Samoa skipped a whole day in 2011."
10. `python3 -m unittest`. Say: "One command runs all 69 tests. One of them checks about 38,000 real clock changes in every zone against the zone data."
11. Close. Say: "Python standard library only. The README lists every edge case we test and every case we do not handle."

`./demo.sh` runs steps 2 to 10 in one go.
