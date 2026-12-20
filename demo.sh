#!/bin/sh
cd "$(dirname "$0")" || exit 1
while IFS= read -r cmd; do
  printf '\n$ %s\n' "$cmd"
  sh -c "$cmd" 2>&1
done <<'LIST'
python3 precision.py "2026-07-01 12:00" America/New_York
python3 precision.py "2026-11-01 01:30" America/New_York
python3 precision.py "2026-03-08 02:30" America/New_York
python3 precision.py "2026-03-02 09:00" America/New_York --also Europe/London --weekly 40
python3 precision.py "2026-11-01 01:30" America/New_York --also Europe/London --also Asia/Kolkata
python3 precision.py "2026-10-04 02:15" Australia/Lord_Howe
python3 precision.py "2026-06-15 12:00" Asia/Kathmandu
python3 precision.py "2026-02-29 12:00" Europe/London
python3 precision.py "2011-12-30 12:00" Pacific/Apia
python3 -m unittest
LIST
