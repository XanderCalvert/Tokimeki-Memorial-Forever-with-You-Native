"""Read one named file from a player-supplied dump.

Opens a cue or Track 1 bin, identifies the dump when possible, prints the
file bytes, and leaves the dump unchanged.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import check_disc
import disc


def file_sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def dump_sha1(target: Path) -> list[str]:
    _cue, tracks = check_disc.resolve_tracks(target)
    return [check_disc.sha1_file(path) for path in tracks]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump", help="Path to a .cue or Track 1 .bin")
    parser.add_argument("path", help="File path on the disc, for example SYSTEM.CNF")
    parser.add_argument(
        "--text",
        action="store_true",
        help="Print the file as text instead of a summary",
    )
    args = parser.parse_args(argv)
    dump_path = Path(args.dump)

    try:
        before = dump_sha1(dump_path)
        db = check_disc.load_db(check_disc.DEFAULT_DB)
        cue_path, tracks = check_disc.resolve_tracks(dump_path)
        hashed = check_disc.hash_tracks(tracks)
        matched = check_disc.match_disc(db, hashed)
        with disc.DiscImage.open(dump_path) as image:
            entry = image.find(args.path)
            data = image.read_file(args.path)
        after = dump_sha1(dump_path)
    except (FileNotFoundError, ValueError, disc.DiscError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"dump: {dump_path}")
    if cue_path is not None:
        print(f"cue: {cue_path}")
    if matched is None:
        print("match: unknown")
    else:
        print(f"match: {matched['id']}")
    print(f"path: {entry.path}")
    print(f"lba: {entry.extent}")
    print(f"size: {entry.size}")
    print(f"sha1: {file_sha1(data)}")
    print(f"dump_unchanged: {'yes' if before == after else 'no'}")
    if before != after:
        return 1
    if args.text:
        sys.stdout.write(data.decode("ascii", errors="replace"))
        if not data.endswith(b"\n"):
            sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
