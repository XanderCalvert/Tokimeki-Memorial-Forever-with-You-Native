"""Identify every dump stored under source/.

Looks for a .cue in each source/<disc-id>/ folder and runs the same
identity check as check_disc.py. Writes nothing.
"""
from __future__ import annotations

import sys
from pathlib import Path

import check_disc

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
SKIP = {"archives"}


def cue_files(folder: Path) -> list[Path]:
    return sorted(path for path in folder.glob("*.cue") if path.is_file())


def main() -> int:
    if not SOURCE.is_dir():
        print(f"error: missing {SOURCE}", file=sys.stderr)
        return 2

    db = check_disc.load_db(check_disc.DEFAULT_DB)
    folders = sorted(
        path for path in SOURCE.iterdir() if path.is_dir() and path.name not in SKIP
    )
    if not folders:
        print("error: no dump folders in source/", file=sys.stderr)
        return 2

    status = 0
    found = 0
    for folder in folders:
        cues = cue_files(folder)
        if not cues:
            print(f"{folder.name}: no .cue")
            status = 1
            continue
        if len(cues) > 1:
            print(f"{folder.name}: more than one .cue")
            status = 1
            continue
        found += 1
        print(f"== {folder.name} ==")
        result = check_disc.report(cues[0], db)
        if result != 0:
            status = result
        print()

    if found == 0:
        print("error: no dumps found in source/", file=sys.stderr)
        return 2
    return status


if __name__ == "__main__":
    sys.exit(main())
