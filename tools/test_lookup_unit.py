import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import disc
import lookup_unit
import serifu
from test_disc import dir_record, make_mode2_sector

ROOT = Path(__file__).resolve().parents[1]
REV4_CUE = (
    ROOT
    / "source"
    / "japan-rev4"
    / "Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
)
PROOF_UNIT_ID = "f15b7969b38797d9"
# Invented Shift-JIS, not dump text: あい + 0x71 + うえ
SYNTHETIC_BANK = bytes.fromhex("82a082a27182a482a60000")


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def build_nested_iso(path: Path, file_path: str, data: bytes) -> None:
    parts = [part for part in file_path.replace("\\", "/").split("/") if part]
    if len(parts) < 2:
        raise ValueError("nested ISO helper needs at least one directory")
    sectors = [make_mode2_sector(b"", lba) for lba in range(32)]
    pvd = bytearray(disc.FORM1_DATA_LEN)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[6] = 1
    pvd[40:72] = b"TESTVOLUME                      "
    root_record = dir_record(b"\x00", 22, disc.FORM1_DATA_LEN, True)
    pvd[156 : 156 + len(root_record)] = root_record
    sectors[16] = make_mode2_sector(bytes(pvd), 16)

    directories = parts[:-1]
    filename = parts[-1]
    dir_lbas = [22] + list(range(23, 23 + len(directories)))
    file_lba = 23 + len(directories)

    for index, lba in enumerate(dir_lbas):
        parent = 22 if index == 0 else dir_lbas[index - 1]
        directory = bytearray()
        directory += dir_record(b"\x00", lba, disc.FORM1_DATA_LEN, True)
        directory += dir_record(b"\x01", parent, disc.FORM1_DATA_LEN, True)
        if index < len(directories):
            directory += dir_record(
                directories[index].upper().encode("ascii"),
                dir_lbas[index + 1],
                disc.FORM1_DATA_LEN,
                True,
            )
        else:
            directory += dir_record(
                filename.upper().encode("ascii") + b";1",
                file_lba,
                len(data),
                False,
            )
        sectors[lba] = make_mode2_sector(bytes(directory), lba)

    offset = 0
    lba = file_lba
    while offset < len(data) or (offset == 0 and not data):
        chunk = data[offset : offset + disc.FORM1_DATA_LEN]
        while len(sectors) <= lba:
            sectors.append(make_mode2_sector(b"", len(sectors)))
        sectors[lba] = make_mode2_sector(chunk, lba)
        offset += disc.FORM1_DATA_LEN
        lba += 1
        if not data:
            break
    path.write_bytes(b"".join(sectors))


class LookupUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.track1 = self.root / "game (Track 1).bin"
        self.cue = self.root / "game.cue"
        build_nested_iso(self.track1, "CDROM/SERIFU/GEKO.BIN", SYNTHETIC_BANK)
        self.cue.write_text(
            'FILE "game (Track 1).bin" BINARY\n'
            "  TRACK 01 MODE2/2352\n",
            encoding="utf-8",
        )
        units = serifu.build_units(
            SYNTHETIC_BANK, "SERIFU/GEKO.BIN", "/CDROM/SERIFU/GEKO.BIN"
        )
        self.unit = units[0]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_synthetic_unit_keeps_control(self) -> None:
        self.assertEqual(self.unit.japanese, "あいうえ")
        self.assertEqual(
            [(segment.type, segment.hex) for segment in self.unit.segments],
            [("text", "82a082a2"), ("control", "71"), ("text", "82a482a6")],
        )

    def test_lookup_falls_back_to_japanese(self) -> None:
        before = sha1_file(self.track1)
        with disc.DiscImage.open(self.cue) as image:
            unit = serifu.find_unit(serifu.load_units(image), self.unit.id)
        resolved = serifu.resolve_unit(unit, {})
        self.assertTrue(resolved["fallback"])
        self.assertEqual(resolved["language"], "ja")
        self.assertEqual(resolved["text"], "あいうえ")
        self.assertEqual(sha1_file(self.track1), before)

    def test_longer_english_keeps_control(self) -> None:
        english = {
            self.unit.id: {
                "id": self.unit.id,
                "source_unit_sha256": serifu.sha256_hex(self.unit.raw),
                "segments": [
                    {
                        "type": "text",
                        "source_segment": 0,
                        "english": "Shall we walk home together?",
                    },
                    {"type": "control_ref", "source_segment": 1},
                    {
                        "type": "text",
                        "source_segment": 2,
                        "english": "Yes, I will go on ahead.",
                    },
                ],
            }
        }
        resolved = serifu.resolve_unit(self.unit, english)
        self.assertFalse(resolved["fallback"])
        self.assertTrue(resolved["longer_than_japanese"])
        self.assertEqual(
            resolved["text"],
            "Shall we walk home together?Yes, I will go on ahead.",
        )
        self.assertEqual(
            resolved["template"],
            "Shall we walk home together?[CTRL_71]Yes, I will go on ahead.",
        )

    def test_locked_segment_edit_is_rejected(self) -> None:
        bad = {
            self.unit.id: {
                "id": self.unit.id,
                "segments": [
                    {"type": "text", "source_segment": 0, "english": "Hello"},
                    {
                        "type": "control_ref",
                        "source_segment": 1,
                        "english": "nope",
                    },
                    {"type": "text", "source_segment": 2, "english": "Bye"},
                ],
            }
        }
        with self.assertRaises(serifu.ScriptError):
            serifu.resolve_unit(self.unit, bad)

    def test_empty_dictionary_entry_falls_back(self) -> None:
        resolved = serifu.resolve_unit(
            self.unit,
            {
                self.unit.id: {
                    "id": self.unit.id,
                    "segments": [
                        {"type": "text", "source_segment": 0, "english": ""},
                        {"type": "control_ref", "source_segment": 1},
                        {"type": "text", "source_segment": 2, "english": ""},
                    ],
                }
            },
        )
        self.assertTrue(resolved["fallback"])
        self.assertEqual(resolved["text"], self.unit.japanese)

    def test_cli_lookup(self) -> None:
        before = sha1_file(self.track1)
        self.assertEqual(lookup_unit.main([str(self.cue), self.unit.id]), 0)
        self.assertEqual(sha1_file(self.track1), before)

    def test_missing_unit(self) -> None:
        self.assertEqual(lookup_unit.main([str(self.cue), "0000000000000000"]), 2)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_proof_unit(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        with disc.DiscImage.open(REV4_CUE) as image:
            data = image.read_file("CDROM/SERIFU/GEKO.BIN")
            units = serifu.build_units(
                data, "SERIFU/GEKO.BIN", "/CDROM/SERIFU/GEKO.BIN"
            )
            unit = serifu.find_unit(units, PROOF_UNIT_ID)
        self.assertEqual(unit.source_file, "SERIFU/GEKO.BIN")
        self.assertEqual(unit.start, 0x1C9C)
        self.assertTrue(unit.japanese)
        controls = [segment for segment in unit.segments if segment.type == "control"]
        self.assertTrue(controls)
        self.assertTrue(all(segment.type != "text" for segment in controls))
        self.assertIn("71", [segment.hex for segment in controls])
        resolved = serifu.resolve_unit(unit, {})
        self.assertTrue(resolved["fallback"])
        self.assertEqual(resolved["text"], unit.japanese)
        self.assertEqual(
            lookup_unit.main([str(REV4_CUE), PROOF_UNIT_ID, "--dict", str(self.root)]),
            0,
        )
        self.assertEqual(sha1_file(track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_english_replacement(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        with disc.DiscImage.open(REV4_CUE) as image:
            units = serifu.load_units(image)
            unit = serifu.find_unit(units, PROOF_UNIT_ID)
            following = serifu.next_unit(units, unit)
        dictionary = serifu.load_dictionary(ROOT / "translations" / "en-GB")
        resolved = serifu.resolve_unit(unit, dictionary, following)
        self.assertFalse(resolved["fallback"])
        self.assertEqual(resolved["language"], "en")
        self.assertTrue(resolved["longer_than_japanese"])
        self.assertGreater(len(resolved["text"]), len(unit.japanese))
        self.assertIn("[CTRL_71]", resolved["template"])
        self.assertEqual(
            [segment["hex"] for segment in resolved["segments"] if segment["locked"]],
            ["71"],
        )
        self.assertIsNotNone(following)
        self.assertEqual(resolved["next_id"], following.id)
        self.assertEqual(following.id, "a8b506ab5b619a68")
        self.assertEqual(
            lookup_unit.main([str(REV4_CUE), PROOF_UNIT_ID]),
            0,
        )
        self.assertEqual(sha1_file(track1), before)


class DictionaryLoadTests(unittest.TestCase):
    def test_missing_folder(self) -> None:
        self.assertEqual(serifu.load_dictionary(Path("no-such-dictionary")), {})

    def test_reads_unit_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "GEKO.json").write_text(
                json.dumps({"abc": {"id": "abc", "segments": []}}),
                encoding="utf-8",
            )
            loaded = serifu.load_dictionary(folder)
            self.assertIn("abc", loaded)


if __name__ == "__main__":
    unittest.main()
