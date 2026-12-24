import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
TOOLS = ROOT / "tools"
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import host
import session
from test_disc import build_iso_track

REV4_CUE = (
    ROOT
    / "source"
    / "japan-rev4"
    / "Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
)
PROOF_ENGLISH = (
    "Do you want to walk home with me after this?"
    "Yes, that sounds good. I will go on ahead now."
)


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


class HostSessionTests(unittest.TestCase):
    def test_unknown_dump_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            track1 = root / "game (Track 1).bin"
            cue = root / "game.cue"
            build_iso_track(track1, {"SYSTEM.CNF": b"BOOT = cdrom:PSX.EXE;1\r\n"})
            cue.write_text(
                'FILE "game (Track 1).bin" BINARY\n'
                "  TRACK 01 MODE2/2352\n",
                encoding="utf-8",
            )
            with self.assertRaises(session.HostError):
                session.load_proof(cue)
            self.assertEqual(
                host.main(["--dump", str(cue), "--headless"]),
                2,
            )

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_headless_proof(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        loaded = session.load_proof(REV4_CUE)
        self.assertEqual(loaded["match"], "japan-rev4")
        self.assertEqual(loaded["unit"]["id"], session.PROOF_UNIT_ID)
        self.assertEqual(loaded["unit"]["language"], "en")
        self.assertFalse(loaded["unit"]["fallback"])
        self.assertEqual(loaded["unit"]["text"], PROOF_ENGLISH)
        self.assertTrue(loaded["dump_unchanged"])
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--headless"]),
            0,
        )
        self.assertEqual(sha1_file(track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_scene_wraps_and_branches(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        loaded = session.load_scene(REV4_CUE, given_name="Alex", choice=0)
        played = loaded["scene"]
        self.assertEqual(loaded["match"], "japan-rev4")
        self.assertEqual(played["speaker"], "Shiori")
        self.assertTrue(loaded["dump_unchanged"])
        opening_ids = [unit["id"] for unit in played["opening"]]
        self.assertEqual(opening_ids[-1], session.PROOF_UNIT_ID)
        name_unit = next(
            unit for unit in played["opening"] if unit["id"] == "dc8f4627f19c006f"
        )
        self.assertIn("Alex", name_unit["player_text"])
        self.assertIn("50", name_unit["controls"])
        choice = played["opening"][-1]
        self.assertEqual(choice["choices"][0][:2], "Do")
        self.assertIn("71", choice["controls"])
        branch_ids = [unit["id"] for unit in played["branch"]]
        self.assertEqual(branch_ids[0], "a8b506ab5b619a68")
        long_unit = played["branch"][0]
        self.assertGreater(len(long_unit["pages"]), 1)
        self.assertEqual(
            host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--scene",
                    "--given-name",
                    "Alex",
                    "--choice",
                    "1",
                    "--headless",
                ]
            ),
            0,
        )
        lower = session.load_scene(REV4_CUE, given_name="Alex", choice=1)
        self.assertEqual(lower["scene"]["branch"][0]["id"], "ff6acd0fd9bb6059")
        self.assertNotIn("Alex", lower["scene"]["branch"][0]["player_text"])
        self.assertEqual(sha1_file(track1), before)


if __name__ == "__main__":
    unittest.main()
