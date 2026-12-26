import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
TOOLS = ROOT / "tools"
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import bs
import bustup
import disc
import host
import nbn
import session
import tim

REV4_CUE = (
    ROOT
    / "source"
    / "japan-rev4"
    / "Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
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


class SyntheticGfxTests(unittest.TestCase):
    def test_nbn_reads_low_nibble_first(self) -> None:
        palette = [(index, 0, 0) for index in range(16)]
        sheet = nbn.decode_4bpp(bytes([0x21, 0x43]), palette, width=4)
        self.assertEqual(sheet["width"], 4)
        self.assertEqual(sheet["height"], 1)
        self.assertEqual(list(sheet["indices"]), [1, 2, 3, 4])

    def test_tim_rejects_short_file(self) -> None:
        with self.assertRaises(tim.TimError):
            tim.parse_tim(b"\x10\x00\x00\x00")

    def test_bs_rejects_bad_magic(self) -> None:
        with self.assertRaises(bs.BsError):
            bs.parse_header(b"\x00" * 8)

    def test_bustup_rejects_short_file(self) -> None:
        with self.assertRaises(bustup.BustupError):
            bustup.decode(b"\x06\x00")


class Rev4GfxTests(unittest.TestCase):
    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_dialogue_and_hub_use_dump_art(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        with disc.DiscImage.open(REV4_CUE) as image:
            import gfx

            dialogue = gfx.load_dialogue(image)
            hub = gfx.load_hub(image)
        self.assertEqual((dialogue["width"], dialogue["height"]), (320, 240))
        self.assertEqual((hub["width"], hub["height"]), (320, 240))
        self.assertEqual(len(dialogue["rgb"]), 320 * 240 * 3)
        self.assertEqual(len(hub["rgb"]), 320 * 240 * 3)
        self.assertEqual(dialogue["street"], "320x160")
        self.assertEqual(dialogue["bust"], "128x160")
        self.assertEqual(hub["room"], "320x240")
        self.assertEqual(dialogue["sources"]["street"], "/CDROM/BS/D_01_49.BS")
        self.assertEqual(dialogue["sources"]["bust"], "/CDROM/BUSTUP/HU01.BIN")
        self.assertEqual(hub["sources"]["room"], "/CDROM/BS/X_02_07.BS")
        self.assertGreater(len(set(dialogue["rgb"])), 16)
        self.assertGreater(len(set(hub["rgb"])), 16)
        self.assertEqual(sha1_file(track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_host_headless_scene_and_hub(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        loaded = session.load_scene(REV4_CUE, given_name="Alex")
        self.assertEqual(loaded["graphics"]["kind"], "dialogue")
        self.assertEqual(loaded["graphics"]["date"], "95-04-12")
        self.assertTrue(loaded["dump_unchanged"])
        hub = session.load_hub(REV4_CUE)
        self.assertEqual(hub["graphics"]["kind"], "hub")
        self.assertEqual(hub["graphics"]["date"], "95-04-04")
        self.assertEqual(hub["graphics"]["night_bedroom"], "not_confirmed")
        self.assertTrue(hub["dump_unchanged"])
        self.assertEqual(
            host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--scene",
                    "--given-name",
                    "Alex",
                    "--headless",
                ]
            ),
            0,
        )
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--hub", "--headless"]),
            0,
        )
        self.assertEqual(sha1_file(track1), before)


if __name__ == "__main__":
    unittest.main()
