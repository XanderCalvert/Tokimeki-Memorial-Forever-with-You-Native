import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import check_disc


def write_bytes(path: Path, data: bytes) -> str:
    path.write_bytes(data)
    return hashlib.sha1(data).hexdigest()


class CheckDiscTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.track1 = self.root / "game (Track 1).bin"
        self.track2 = self.root / "game (Track 2).bin"
        self.cue = self.root / "game.cue"
        self.sha1 = write_bytes(self.track1, b"track-one-bytes")
        self.sha2 = write_bytes(self.track2, b"track-two-bytes")
        self.cue.write_text(
            'FILE "game (Track 1).bin" BINARY\n'
            "  TRACK 01 MODE2/2352\n"
            'FILE "game (Track 2).bin" BINARY\n'
            "  TRACK 02 AUDIO\n",
            encoding="utf-8",
        )
        self.db = {
            "shared_track2": {"size": self.track2.stat().st_size, "sha1": self.sha2},
            "discs": [
                {
                    "id": "fixture",
                    "title": "Fixture",
                    "serial": "TEST",
                    "header": "TEST",
                    "support": "primary",
                    "track1": {
                        "size": self.track1.stat().st_size,
                        "sha1": self.sha1,
                    },
                }
            ],
        }
        self.db_path = self.root / "discs.json"
        self.db_path.write_text(json.dumps(self.db), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_cue_match(self) -> None:
        self.assertEqual(check_disc.report(self.cue, self.db), 0)

    def test_bin_finds_cue(self) -> None:
        cue_path, tracks = check_disc.resolve_tracks(self.track1)
        self.assertEqual(cue_path, self.cue.resolve())
        self.assertEqual(tracks[0], self.track1.resolve())

    def test_unknown_hash(self) -> None:
        other = self.root / "other.bin"
        write_bytes(other, b"not-a-known-dump")
        self.assertEqual(check_disc.report(other, self.db), 1)

    def test_missing_path(self) -> None:
        missing = self.root / "missing.cue"
        self.assertEqual(
            check_disc.main([str(missing), "--db", str(self.db_path)]),
            2,
        )


if __name__ == "__main__":
    unittest.main()
