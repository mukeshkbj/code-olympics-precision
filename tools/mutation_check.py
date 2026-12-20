import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EQUIVALENT = "if any(utc.astimezone(zone)"
MUTANTS = [
    ("for fold in (0, 1)]", "for fold in (1, 0)]"),
    ("for fold in (0, 1)]", "for fold in (0, 0)]"),
    ("if all(utc.astimezone(zone)", EQUIVALENT),
    ("if shift == timedelta(0):", "if shift == timedelta(1):"),
    ("[T ]", "[T ]?"),
    ("TIME_RE.fullmatch(text.strip(PAD))", "TIME_RE.fullmatch(text)"),
    ('PAD = " \\t\\r\\n"', "PAD = None"),
    ("ZONES.get(name.strip(PAD).lower())", "ZONES.get(name)"),
    ("for reading in readings)\n    except OverflowError:", "for reading in readings)\n    except KeyError:"),
    (
        'Resolution("overlap", local, key, utcs, offsets, shift)',
        'Resolution("overlap", local, key, utcs[::-1], offsets, shift)',
    ),
    ("utcs[0].astimezone(zone))", "utcs[1].astimezone(zone))"),
    ('("second" if local.fold else "first")', '("first" if local.fold else "second")'),
    ("1 - local.fold", "local.fold"),
    ('return 0 if result.status == "valid" else 1', "return 0"),
    ("shifted.replace(tzinfo=None).isoformat", "shifted.isoformat"),
    ("if name.upper() not in REFUSED}", "if True}"),
    ('(f":{secs:02}" if secs else "")', '""'),
    ("got {text[:40]!r}", "got {text!r}"),
    ("{name[:40]!r}", "{name!r}"),
    ("list(dict.fromkeys(find_zone(zone) for zone in args.also))", "[find_zone(zone) for zone in args.also]"),
    ("if not attendee_zones:", "if False:"),
]


def survives(old, new):
    with tempfile.TemporaryDirectory() as tmp:
        skip = shutil.ignore_patterns(".git", "__pycache__", "demo", "docs")
        shutil.copytree(ROOT, tmp, dirs_exist_ok=True, ignore=skip)
        source = Path(tmp, "precision.py")
        text = source.read_text()
        if text.count(old) != 1:
            sys.exit(f"mutation does not match exactly once: {old!r}")
        source.write_text(text.replace(old, new))
        run = subprocess.run([sys.executable, "-m", "unittest"], cwd=tmp, capture_output=True)
        return run.returncode == 0


def main():
    survivors = []
    for old, new in MUTANTS:
        alive = survives(old, new)
        print("SURVIVED" if alive else "killed  ", old.splitlines()[0][:70], "->", new.splitlines()[0][:50])
        if alive:
            survivors.append(new)
    print(f"{len(MUTANTS) - len(survivors)} of {len(MUTANTS)} mutants killed")
    return 0 if survivors == [EQUIVALENT] else 1


if __name__ == "__main__":
    sys.exit(main())
