import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
TOOLS = ROOT / "tools"
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import disc
import event
import host
import scene
import session

REV4_CUE = (
    ROOT
    / "source"
    / "japan-rev4"
    / "Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
)
MAPPED_SCENE = ROOT / "data" / "scenes" / "shiori-first.json"


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


class Rev4EventTests(unittest.TestCase):
    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_dump_tables_rebuild_the_first_shiori_encounter(self) -> None:
        mapped = json.loads(MAPPED_SCENE.read_text(encoding="utf-8"))
        with disc.DiscImage.open(REV4_CUE) as image:
            loaded = event.load_geko_first(image, {})
        self.assertEqual(loaded["opening"], mapped["opening"])
        self.assertEqual(loaded["branches"], mapped["branches"])
        self.assertEqual(loaded["choice_unit"], mapped["choice_unit"])
        self.assertEqual(loaded["outer_table"], "0x801996b8")
        self.assertEqual(loaded["event_files"], 78)
        self.assertEqual(loaded["event_bytecode"], "not_confirmed")
        self.assertEqual(loaded["speaker_entry"]["id"], "69e879583672ab6b")
        self.assertTrue(loaded["speaker_entry"]["fallback"])

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_host_scene_uses_dump_tables_and_dictionary_speaker(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        loaded = session.load_scene(REV4_CUE, given_name="Alex", choice=0)
        played = loaded["scene"]
        self.assertEqual(played["speaker"], "Shiori")
        self.assertEqual(played["speaker_language"], "en")
        self.assertEqual(played["source"], "SERIFU/GEKO.BIN")
        self.assertEqual(played["overlay"], "EXEDIR/GEKO.EXN")
        self.assertEqual(
            [unit["id"] for unit in played["opening"]],
            [
                "23cb6b2d1c0c6652",
                "67cb7e22f18ce2c4",
                "dc8f4627f19c006f",
                "e180f641b3055ed9",
                "f15b7969b38797d9",
            ],
        )
        self.assertEqual(
            [unit["id"] for unit in played["branch"]],
            [
                "a8b506ab5b619a68",
                "d89df4fe6cd34a7c",
                "f90948fe3f62a2e1",
                "4e6527a59849b847",
            ],
        )
        name_unit = next(
            unit for unit in played["opening"] if unit["id"] == "dc8f4627f19c006f"
        )
        self.assertIn("Alex", name_unit["player_text"])
        self.assertIn("50", name_unit["controls"])
        self.assertIn("71", played["opening"][-1]["controls"])
        lower = session.load_scene(REV4_CUE, given_name="Alex", choice=1)
        self.assertEqual(lower["scene"]["branch"][0]["id"], "ff6acd0fd9bb6059")
        self.assertEqual(sha1_file(track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_missing_speaker_dictionary_falls_back_to_japanese(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            loaded = session.load_scene(
                REV4_CUE, Path(folder), given_name="Alex"
            )
        self.assertEqual(loaded["scene"]["speaker_language"], "ja")
        self.assertTrue(loaded["scene"]["speaker"])

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_headless_scene_prints_dump_source(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--scene",
                    "--given-name",
                    "Alex",
                    "--choice",
                    "0",
                    "--headless",
                ]
            )
        self.assertEqual(code, 0)
        output = buffer.getvalue()
        self.assertIn("scene_source: SERIFU/GEKO.BIN", output)
        self.assertIn("scene_overlay: EXEDIR/GEKO.EXN", output)
        self.assertIn("speaker: Shiori", output)
        self.assertIn("unit: f15b7969b38797d9", output)
        self.assertIn("dump_unchanged: yes", output)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_mapped_scene_file_still_plays(self) -> None:
        loaded = session.load_scene(
            REV4_CUE,
            scene_path=scene.DEFAULT_SCENE,
            given_name="Alex",
            choice=1,
        )
        self.assertEqual(loaded["scene"]["branch"][0]["id"], "ff6acd0fd9bb6059")


if __name__ == "__main__":
    unittest.main()
