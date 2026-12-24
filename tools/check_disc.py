"""Identify a player-supplied Tokimeki Memorial dump.

Reads a .cue or Track 1 .bin, hashes the tracks, and matches them against
data/discs.json. Writes nothing. Ships no game data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "discs.json"
FILE_RE = re.compile(r'FILE\s+"([^"]+)"\s+(\S+)', re.IGNORECASE)
CHUNK = 1024 * 1024


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def load_db(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def parse_cue(cue_path: Path) -> list[Path]:
    tracks = []
    for line in cue_path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = FILE_RE.search(line)
        if match:
            tracks.append((cue_path.parent / match.group(1)).resolve())
    if not tracks:
        raise ValueError(f"no FILE entries in {cue_path}")
    return tracks


def resolve_tracks(target: Path) -> tuple[Path | None, list[Path]]:
    target = target.resolve()
    if not target.exists():
        raise FileNotFoundError(target)
    if target.suffix.lower() == ".cue":
        return target, parse_cue(target)
    if target.suffix.lower() == ".bin":
        cue = target.with_suffix(".cue")
        sibling_cue = None
        if cue.exists():
            sibling_cue = cue
        else:
            matches = sorted(target.parent.glob("*.cue"))
            for candidate in matches:
                try:
                    tracks = parse_cue(candidate)
                except ValueError:
                    continue
                if target in tracks:
                    sibling_cue = candidate
                    break
        if sibling_cue is not None:
            return sibling_cue, parse_cue(sibling_cue)
        return None, [target]
    raise ValueError(f"expected a .cue or .bin path, got {target}")


def hash_tracks(tracks: list[Path]) -> list[dict]:
    hashed = []
    for index, path in enumerate(tracks, start=1):
        if not path.exists():
            raise FileNotFoundError(path)
        hashed.append(
            {
                "track": index,
                "path": str(path),
                "size": path.stat().st_size,
                "sha1": sha1_file(path),
            }
        )
    return hashed


def match_disc(db: dict, hashed: list[dict]) -> dict | None:
    if not hashed:
        return None
    track1 = hashed[0]
    for disc in db["discs"]:
        ident = disc["track1"]
        if track1["sha1"] == ident["sha1"] and track1["size"] == ident["size"]:
            return disc
    return None


def report(target: Path, db: dict) -> int:
    cue_path, tracks = resolve_tracks(target)
    hashed = hash_tracks(tracks)
    disc = match_disc(db, hashed)

    print(f"input: {target}")
    if cue_path is not None:
        print(f"cue: {cue_path}")
    for item in hashed:
        print(
            f"track {item['track']}: size={item['size']} sha1={item['sha1']}"
        )

    if disc is None:
        print("match: unknown")
        return 1

    print(f"match: {disc['id']}")
    print(f"title: {disc['title']}")
    print(f"serial: {disc['serial']}")
    print(f"header: {disc['header']}")
    print(f"support: {disc['support']}")

    shared = db.get("shared_track2")
    if shared and len(hashed) > 1:
        track2_ok = (
            hashed[1]["sha1"] == shared["sha1"] and hashed[1]["size"] == shared["size"]
        )
        print(f"track2: {'ok' if track2_ok else 'unexpected'}")
        if not track2_ok:
            return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="Path to a .cue or Track 1 .bin")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="Disc identity table")
    args = parser.parse_args(argv)
    try:
        return report(Path(args.path), load_db(Path(args.db)))
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
