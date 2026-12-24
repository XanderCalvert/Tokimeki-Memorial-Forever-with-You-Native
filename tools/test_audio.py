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

import cdda
import disc
import host
import movie
import seq
import session
import vab
import xa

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


class SyntheticAudioTests(unittest.TestCase):
    def test_wav_header_and_clip(self) -> None:
        from wav import pcm_wav, stereo_s16

        pcm = stereo_s16([0, 1000, -1000])
        wav = pcm_wav(pcm, 2, 37800)
        self.assertEqual(wav[:4], b"RIFF")
        self.assertIn(b"WAVE", wav[:16])
        self.assertEqual(len(pcm), 12)

    def test_xa_rejects_short_sector(self) -> None:
        with self.assertRaises(xa.XaError):
            xa.decode_sector(b"\x00" * 16, 0x04, {0: [0, 0], 1: [0, 0]})

    def test_vab_rejects_bad_magic(self) -> None:
        with self.assertRaises(vab.VabError):
            vab.parse_vh(b"XXXX" + b"\x00" * 40)

    def test_seq_rejects_missing_magic(self) -> None:
        with self.assertRaises(seq.SeqError):
            seq.parse_seq(b"\x00" * 32)


class Rev4AudioTests(unittest.TestCase):
    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_dump_audio_and_movies(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        track2 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 2).bin"
        )
        before1 = sha1_file(track1)
        before2 = sha1_file(track2)
        track = cdda.load_track2(REV4_CUE, seconds=1.0)
        self.assertGreater(track["peak"], 1000)
        self.assertEqual(track["sample_rate"], 44100)
        with disc.DiscImage.open(REV4_CUE) as image:
            fuji = image.find("/CDROM/XA_G/FUJISAKI.XA")
            self.assertTrue(image.sector_info(fuji.extent)["form2"])
            voice = xa.load_clip(image, "/CDROM/XA_G/FUJISAKI.XA", 0)
            self.assertEqual(voice["coding"], 0x04)
            self.assertEqual(voice["file_id"], 2)
            self.assertGreater(voice["rms"], 500)
            self.assertLess(voice["seconds"], 3.0)
            sfx = vab.load_sfx(image)
            self.assertGreater(sfx["peak"], 1000)
            music = seq.render(image, "/CDROM/VAB_SEQ/FUJI_VOL", seconds=2.0)
            self.assertEqual(music["prefix"], 80)
            self.assertGreater(music["rms"], 200)
            konami = movie.inspect_movie(image, "/KONAMIC3.STR")
            self.assertEqual((konami["width"], konami["height"]), (320, 240))
            self.assertEqual(konami["frames"], 168)
            frame = movie.decode_frame(image, "/KONAMIC3.STR", 30)
            self.assertEqual((frame["width"], frame["height"]), (320, 240))
            self.assertGreater(sum(1 for byte in frame["rgb"] if byte), 1000)
            opening = movie.inspect_movie(image, "/OPENXA.STR")
            self.assertEqual((opening["width"], opening["height"]), (288, 192))
            self.assertEqual(opening["frames"], 829)
        loaded = session.load_scene(REV4_CUE, given_name="Alex")
        self.assertEqual(loaded["graphics"]["kind"], "dialogue")
        self.assertGreater(loaded["audio"]["bgm"]["peak"], 1000)
        self.assertEqual(loaded["audio"]["bgm"]["path"], "/CDROM/VAB_SEQ/FUJI_VOL.SEQ")
        self.assertNotIn("voice", loaded["audio"])
        self.assertTrue(loaded["dump_unchanged"])
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--scene", "--headless"]),
            0,
        )
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--cdda", "--headless"]),
            0,
        )
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--xa", "--headless"]),
            0,
        )
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--seq", "--headless"]),
            0,
        )
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--sfx", "--headless"]),
            0,
        )
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--movie", "konami", "--headless"]),
            0,
        )
        self.assertEqual(sha1_file(track1), before1)
        self.assertEqual(sha1_file(track2), before2)


if __name__ == "__main__":
    unittest.main()
