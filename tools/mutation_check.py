import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE, WEEKLY, RENDER, CLI = (f"tzcheck/{name}.py" for name in ("core", "weekly", "render", "cli"))
EQUIVALENT = "if any(utc.astimezone(zone)"
MUTANTS = [
    (CORE, "for fold in (0, 1)]", "for fold in (1, 0)]"),
    (CORE, "for fold in (0, 1)]", "for fold in (0, 0)]"),
    (CORE, "if all(utc.astimezone(zone)", EQUIVALENT),
    (CORE, "if shift == timedelta(0):", "if shift == timedelta(1):"),
    (CORE, "[T ]", "[T ]?"),
    (CORE, "TIME_RE.fullmatch(text.strip(PAD))", "TIME_RE.fullmatch(text)"),
    (CORE, 'PAD = " \\t\\r\\n"', "PAD = None"),
    (CORE, "ZONES.get(name.strip(PAD).lower())", "ZONES.get(name)"),
    (CORE, "for reading in readings)\n    except OverflowError:", "for reading in readings)\n    except KeyError:"),
    (
        CORE,
        'Resolution("overlap", local, key, utcs, offsets, shift)',
        'Resolution("overlap", local, key, utcs[::-1], offsets, shift)',
    ),
    (CORE, "utcs[0].astimezone(zone))", "utcs[1].astimezone(zone))"),
    (CORE, '("second" if local.fold else "first")', '("first" if local.fold else "second")'),
    (CORE, "1 - local.fold", "local.fold"),
    (CORE, "if name.upper() not in REFUSED}", "if True}"),
    (CORE, "got {text[:40]!r}", "got {text!r}"),
    (CORE, "{name[:40]!r}", "{name!r}"),
    (CLI, "return 1 if problem else 0", "return 0"),
    (CLI, "or bool(report and report.issues)", ""),
    (CLI, "list(dict.fromkeys(find_zone(zone) for zone in args.also))", "[find_zone(zone) for zone in args.also]"),
    (CLI, "elif report:", "elif False:"),
    (CLI, "[0-9]{1,6}", "\\d{1,6}"),
    (RENDER, "shifted.replace(tzinfo=None).isoformat", "shifted.isoformat"),
    (RENDER, '(f":{secs:02}" if secs else "")', '""'),
    (RENDER, "if not attendee_zones:", "if False:"),
    (RENDER, '("" if count == 1 else "s")', '"s"'),
    (RENDER, "elif period.shift == timedelta(0):", "elif False:"),
    (RENDER, "{period.day_offset:+d}d", "+1d"),
    (RENDER, '"%H:%M:%S" if moment.second else "%H:%M"', '"%H:%M"'),
    (RENDER, "for zone, day, repeat in report.repeats:", "for zone, day, repeat in ():"),
    (RENDER, '"day_offset": period.day_offset', '"day_offset": 0'),
    (RENDER, "for issue in report.issues],\n        \"attendees\"", "for issue in ()],\n        \"attendees\""),
    (RENDER, "if any(period.day_offset for periods", "if False and any(period.day_offset for periods"),
    (WEEKLY, "if not 1 <= meetings <= MAX_MEETINGS:", "if not 1 <= meetings:"),
    (WEEKLY, "MAX_MEETINGS = 520", "MAX_MEETINGS = 519"),
    (WEEKLY, "r.utc[0] if r.utc else", "r.utc[-1] if r.utc else"),
    (WEEKLY, "last.local.time(), last.local.utcoffset())", "last.local.time(), None)"),
    (WEEKLY, "repeats.append((zone, local.date(), repeat))", "repeats.append((zone, when.date(), repeat))"),
    (WEEKLY, "meetings=last.meetings + 1", "meetings=last.meetings + 2"),
    (
        WEEKLY,
        "wall_clock(day_offset, local) - wall_clock(last.day_offset, last.local)",
        "wall_clock(last.day_offset, last.local) - wall_clock(day_offset, local)",
    ),
    (WEEKLY, "timedelta(weeks=week)", "timedelta(days=week)"),
    (WEEKLY, "(local.date() - when.date()).days", "0"),
    (WEEKLY, "minutes=local.minute", "minutes=0"),
    (WEEKLY, 'r.status != "valid")', 'r.status == "gap")'),
]


def survives(path, old, new):
    with tempfile.TemporaryDirectory() as tmp:
        skip = shutil.ignore_patterns(".git", "__pycache__", "demo", "docs")
        shutil.copytree(ROOT, tmp, dirs_exist_ok=True, ignore=skip)
        source = Path(tmp, path)
        text = source.read_text()
        if text.count(old) != 1:
            sys.exit(f"mutation does not match exactly once in {path}: {old!r}")
        source.write_text(text.replace(old, new))
        run = subprocess.run([sys.executable, "-m", "unittest"], cwd=tmp, capture_output=True)
        return run.returncode == 0


def main():
    survivors = []
    for path, old, new in MUTANTS:
        alive = survives(path, old, new)
        print("SURVIVED" if alive else "killed  ", path, old.partition("\n")[0][:60], "->", new.partition("\n")[0][:40])
        if alive:
            survivors.append(new)
    print(f"{len(MUTANTS) - len(survivors)} of {len(MUTANTS)} mutants killed")
    return 0 if survivors == [EQUIVALENT] else 1


if __name__ == "__main__":
    sys.exit(main())
