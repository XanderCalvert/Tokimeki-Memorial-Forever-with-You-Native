import hashlib
import struct
import tempfile
import unittest
from pathlib import Path

import disc
import read_disc_file

ROOT = Path(__file__).resolve().parents[1]
REV4_CUE = (
    ROOT
    / "source"
    / "japan-rev4"
    / "Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
)
SYSTEM_CNF = b"BOOT = cdrom:PSX.EXE;1\r\nTCB = 8\r\nEVENT = 32\r\nSTACK = 801FFF00\r\n"


def sha1_file(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def both_endian_32(value: int) -> bytes:
    return struct.pack("<I", value) + struct.pack(">I", value)


def dir_record(name: bytes, extent: int, size: int, is_dir: bool) -> bytes:
    name_len = len(name)
    rec_len = 33 + name_len
    if rec_len % 2:
        rec_len += 1
    record = bytearray(rec_len)
    record[0] = rec_len
    record[2:10] = both_endian_32(extent)
    record[10:18] = both_endian_32(size)
    record[25] = 0x02 if is_dir else 0x00
    record[28:32] = b"\x01\x00\x00\x01"
    record[32] = name_len
    record[33 : 33 + name_len] = name
    return bytes(record)


def make_mode2_sector(user_data: bytes, lba: int) -> bytes:
    if len(user_data) > disc.FORM1_DATA_LEN:
        raise ValueError("Form 1 user data is 2048 bytes")
    raw = bytearray(disc.SECTOR)
    raw[0:12] = disc.EXPECTED_SYNC
    minutes, remainder = divmod(lba + 150, 75 * 60)
    seconds, frames = divmod(remainder, 75)
    raw[12] = minutes
    raw[13] = seconds
    raw[14] = frames
    raw[15] = 2
    raw[16:24] = b"\x00\x00\x08\x00\x00\x00\x08\x00"
    raw[24 : 24 + len(user_data)] = user_data
    return bytes(raw)


def build_iso_track(path: Path, files: dict[str, bytes]) -> None:
    sectors = [make_mode2_sector(b"", lba) for lba in range(24)]
    pvd = bytearray(disc.FORM1_DATA_LEN)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[6] = 1
    pvd[40:72] = b"TESTVOLUME                      "
    root_record = dir_record(b"\x00", 22, disc.FORM1_DATA_LEN, True)
    pvd[156 : 156 + len(root_record)] = root_record
    sectors[16] = make_mode2_sector(bytes(pvd), 16)

    directory = bytearray()
    directory += dir_record(b"\x00", 22, disc.FORM1_DATA_LEN, True)
    directory += dir_record(b"\x01", 22, disc.FORM1_DATA_LEN, True)
    next_lba = 23
    payloads: list[tuple[int, bytes]] = []
    for name, data in files.items():
        iso_name = name.upper().encode("ascii") + b";1"
        directory += dir_record(iso_name, next_lba, len(data), False)
        payloads.append((next_lba, data))
        next_lba += (len(data) + disc.FORM1_DATA_LEN - 1) // disc.FORM1_DATA_LEN
    sectors[22] = make_mode2_sector(bytes(directory), 22)

    while len(sectors) < next_lba:
        sectors.append(make_mode2_sector(b"", len(sectors)))
    for extent, data in payloads:
        offset = 0
        lba = extent
        while offset < len(data) or (offset == 0 and not data):
            chunk = data[offset : offset + disc.FORM1_DATA_LEN]
            sectors[lba] = make_mode2_sector(chunk, lba)
            offset += disc.FORM1_DATA_LEN
            lba += 1
            if not data:
                break

    path.write_bytes(b"".join(sectors))


class DiscReadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.track1 = self.root / "game (Track 1).bin"
        self.cue = self.root / "game.cue"
        build_iso_track(self.track1, {"SYSTEM.CNF": SYSTEM_CNF})
        self.cue.write_text(
            'FILE "game (Track 1).bin" BINARY\n'
            "  TRACK 01 MODE2/2352\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_reads_named_file(self) -> None:
        before = sha1_file(self.track1)
        with disc.DiscImage.open(self.cue) as image:
            data = image.read_file("SYSTEM.CNF")
        self.assertEqual(data, SYSTEM_CNF)
        self.assertEqual(sha1_file(self.track1), before)

    def test_missing_file(self) -> None:
        with disc.DiscImage.open(self.cue) as image:
            with self.assertRaises(disc.DiscError):
                image.read_file("MISSING.BIN")

    def test_cli_leaves_dump_unchanged(self) -> None:
        before = sha1_file(self.track1)
        self.assertEqual(
            read_disc_file.main([str(self.cue), "SYSTEM.CNF", "--text"]),
            0,
        )
        self.assertEqual(sha1_file(self.track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_system_cnf(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        with disc.DiscImage.open(REV4_CUE) as image:
            data = image.read_file("SYSTEM.CNF")
            entry = image.find("SYSTEM.CNF")
        self.assertEqual(entry.extent, 23)
        self.assertEqual(entry.size, 63)
        self.assertEqual(data, SYSTEM_CNF)
        self.assertEqual(sha1_file(track1), before)


if __name__ == "__main__":
    unittest.main()
