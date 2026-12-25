"""Resolve one dialogue unit by ID from a player-supplied dump.

Prints a dictionary replacement when an entry exists, otherwise the
Japanese fallback. Writes nothing to the dump.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import check_disc
import disc
import serifu

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DICT = ROOT / "translations" / "en-GB"


def dump_sha1(target: Path) -> list[str]:
    _cue, tracks = check_disc.resolve_tracks(target)
    return [check_disc.sha1_file(path) for path in tracks]


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump", help="Path to a .cue or Track 1 .bin")
    parser.add_argument("unit_id", help="16-hex dialogue unit ID")
    parser.add_argument(
        "--dict",
        default=str(DEFAULT_DICT),
        help="Dictionary folder, default translations/en-GB",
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
            units = serifu.load_units(image)
            unit = serifu.find_unit(units, args.unit_id)
            following = serifu.next_unit(units, unit)
        resolved = serifu.resolve_unit(
            unit, serifu.load_dictionary(Path(args.dict)), following
        )
        after = dump_sha1(dump_path)
    except (FileNotFoundError, ValueError, disc.DiscError, serifu.ScriptError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"dump: {dump_path}")
    if cue_path is not None:
        print(f"cue: {cue_path}")
    print(f"match: {matched['id'] if matched else 'unknown'}")
    print(f"id: {resolved['id']}")
    print(f"source: {resolved['source_file']}")
    print(f"path: {resolved['disc_path']}")
    print(f"offset: {resolved['offset']}")
    print(f"language: {resolved['language']}")
    print(f"fallback: {'yes' if resolved['fallback'] else 'no'}")
    print(f"longer_than_japanese: {'yes' if resolved['longer_than_japanese'] else 'no'}")
    print(f"text: {resolved['text']}")
    print(f"template: {resolved['template']}")
    print("segments:")
    for segment in resolved["segments"]:
        locked = "locked" if segment["locked"] else "text"
        shown = segment["text"] if segment["type"] == "text" else segment["hex"]
        print(f"  {segment['type']} {locked} {shown}")
    if resolved["next_id"] is None:
        print("next: none")
    else:
        print(f"next: {resolved['next_id']} {resolved['next_offset']}")
    print(f"dump_unchanged: {'yes' if before == after else 'no'}")
    return 0 if before == after else 1


if __name__ == "__main__":
    sys.exit(main())
