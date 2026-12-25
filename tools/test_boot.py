import hashlib
import struct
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

import boot
import exe
import host
import session
import strings

REV4_CUE = (
    ROOT
    / "source"
    / "japan-rev4"
    / "Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
)
SYSTEM_CNF = b"BOOT = cdrom:PSX.EXE;1\r\nTCB = 8\r\nEVENT = 32\r\nSTACK = 801FFF00\r\n"


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def build_psx_exe(payload: bytes, t_addr: int = 0x80041000, pc0: int = 0x800420D0) -> bytes:
    header = bytearray(exe.HEADER_SIZE)
    header[0:8] = exe.PSX_MAGIC
    struct.pack_into("<IIII", header, 0x10, pc0, 0x800EB540, t_addr, len(payload))
    return bytes(header) + payload


class ExeAndStringTests(unittest.TestCase):
    def test_parse_system_cnf(self) -> None:
        parsed = boot.parse_system_cnf(SYSTEM_CNF)
        self.assertEqual(parsed["boot"], "PSX.EXE")
        self.assertEqual(parsed["tcb"], "8")
        self.assertEqual(parsed["event"], "32")
        self.assertEqual(parsed["stack"], 0x801FFF00)

    def test_map_executable_payload(self) -> None:
        payload = b"\x01\x02\x03\x04" + bytes(12)
        loaded = exe.load_exe("PSX.EXE", build_psx_exe(payload), 0x801FFF00)
        self.assertEqual(loaded.pc0, 0x800420D0)
        self.assertEqual(loaded.t_addr, 0x80041000)
        self.assertEqual(loaded.s_addr, 0x801FFF00)
        self.assertEqual(exe.read_ram(loaded, loaded.t_addr, 4), payload[:4])

    def test_standalone_name_opcode(self) -> None:
        raw = "Name".encode("ascii") + bytes([0x50]) + "end".encode("ascii")
        tokens = strings.tokenize_overlay(raw)
        self.assertEqual(
            [token["op"] for token in tokens],
            ["text", "name", "text"],
        )
        resolved = strings.resolve_string(
            "TEST.BIN",
            0,
            raw,
            {},
            ja_name="AlexSmith",
            en_name="Alex Smith",
        )
        self.assertTrue(resolved["fallback"])
        self.assertIn("AlexSmith", resolved["text"])

    def test_dictionary_replaces_and_inserts_english_name(self) -> None:
        raw = b"JP" + bytes([0x50])
        sid = strings.string_id("TEST.BIN", 4, raw)
        dictionary = {
            sid: {
                "id": sid,
                "source_sha256": hashlib.sha256(raw).hexdigest(),
                "english": "My name is {name}. This line is longer than the dump.",
            }
        }
        resolved = strings.resolve_string(
            "TEST.BIN",
            4,
            raw,
            dictionary,
            ja_name="AlexSmith",
            en_name="Alex Smith",
        )
        self.assertFalse(resolved["fallback"])
        self.assertEqual(
            resolved["text"],
            "My name is Alex Smith. This line is longer than the dump.",
        )


class Rev4BootTests(unittest.TestCase):
    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_boots_to_title_and_opening(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        title = session.load_boot(REV4_CUE)
        booted = title["boot"]
        self.assertEqual(title["match"], "japan-rev4")
        self.assertEqual(booted["cnf"]["boot"], "PSX.EXE")
        self.assertEqual(booted["cnf"]["lba"], 23)
        self.assertEqual(booted["exe"]["lba"], 24)
        self.assertEqual(booted["exe"]["size"], 667648)
        self.assertEqual(booted["exe"]["pc0"], "0x800420d0")
        self.assertEqual(booted["exe"]["t_addr"], "0x80041000")
        self.assertEqual(booted["exe"]["t_size"], 665600)
        self.assertEqual(booted["exe"]["stack"], "0x801fff00")
        self.assertTrue(booted["exe"]["mapped"])
        self.assertEqual(booted["screen"], "title")
        self.assertEqual(booted["memory_card"]["id"], "2b1f0111f2e10693")
        self.assertEqual(booted["memory_card"]["language"], "en")
        self.assertEqual(booted["memory_card"]["text"], "Checking the memory card")
        self.assertEqual(
            [item["path"] for item in booted["opening_files"]],
            ["KONAMIC3.STR", "OPENXA.STR"],
        )
        self.assertEqual(
            host.main(["--dump", str(REV4_CUE), "--boot", "--headless"]),
            0,
        )

        started = session.load_boot(
            REV4_CUE,
            started=True,
            surname="Alex",
            given_name="Smith",
            nickname="Al",
        )
        opening = started["boot"]
        self.assertEqual(opening["screen"], "opening")
        self.assertEqual(
            [item["id"] for item in opening["prompts"]],
            ["e1f6fa52bdb1dde0", "ae6fddd335d53963", "40e868fca2091aa0"],
        )
        self.assertEqual(opening["prompts"][0]["text"], "Will you tell me your surname?")
        intro = opening["intro"][0]
        self.assertEqual(intro["id"], "f6eb7cb11624cb40")
        self.assertIn("Alex Smith", intro["text"])
        self.assertGreater(len(intro["text"]), 20)
        self.assertEqual(opening["intro"][1]["id"], "c8bb39497c368b09")
        self.assertEqual(
            host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--boot",
                    "--start",
                    "--surname",
                    "Alex",
                    "--given-name",
                    "Smith",
                    "--nickname",
                    "Al",
                    "--headless",
                ]
            ),
            0,
        )
        self.assertEqual(sha1_file(track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rev4_boot_falls_back_without_dictionary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            loaded = session.load_boot(REV4_CUE, Path(tmp), started=True)
            prompt = loaded["boot"]["prompts"][0]
            self.assertTrue(prompt["fallback"])
            self.assertEqual(prompt["language"], "ja")
            self.assertTrue(prompt["text"])
            self.assertEqual(loaded["boot"]["screen"], "name_entry")


if __name__ == "__main__":
    unittest.main()
