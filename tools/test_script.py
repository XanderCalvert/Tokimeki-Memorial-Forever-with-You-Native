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

import layout
import script
import serifu


class LayoutTests(unittest.TestCase):
    def test_wraps_long_english(self) -> None:
        rows = layout.wrap_line(
            "Do you want to walk home with me after this?",
            16,
        )
        self.assertGreater(len(rows), 1)
        self.assertTrue(all(len(row) <= 16 for row in rows))
        self.assertEqual(
            " ".join(rows),
            "Do you want to walk home with me after this?",
        )

    def test_pages_when_box_is_full(self) -> None:
        pages = layout.layout_lines(
            [
                "If we walk home together after school today,",
                "the others might start gossiping about the two of us,",
                "and I would find that really embarrassing, so maybe we should wait.",
            ],
            20,
            2,
        )
        self.assertGreater(len(pages), 1)
        self.assertTrue(all(len(page) <= 2 for page in pages))


class ScriptOpTests(unittest.TestCase):
    def test_name_opcode_inserts_given_name(self) -> None:
        raw = "あっ、".encode("shift_jis") + b"\x50" + "。".encode("shift_jis")
        unit = serifu.build_units(raw, "SERIFU/GEKO.BIN", "/CDROM/SERIFU/GEKO.BIN")[0]
        resolved = script.resolve_player_unit(unit, {}, None, "Alex")
        self.assertEqual(resolved["language"], "ja")
        self.assertIn("Alex君", resolved["player_text"])
        self.assertIn("50", resolved["controls"])

    def test_leading_pointer_is_not_a_name_insert(self) -> None:
        raw = bytes.fromhex("508d1980") + "あい。".encode("shift_jis")
        self.assertEqual(serifu.leading_pointer_bytes(raw), 4)
        unit = serifu.build_units(raw, "SERIFU/GEKO.BIN", "/CDROM/SERIFU/GEKO.BIN")[0]
        resolved = script.resolve_player_unit(unit, {}, None, "Alex")
        self.assertNotIn("Alex", resolved["player_text"])
        self.assertTrue(resolved["player_text"].startswith("あい"))
        self.assertIn("50", resolved["controls"])

    def test_choice_keeps_0x71(self) -> None:
        raw = "あい".encode("shift_jis") + b"\x71" + "うえ".encode("shift_jis")
        unit = serifu.build_units(raw, "SERIFU/GEKO.BIN", "/CDROM/SERIFU/GEKO.BIN")[0]
        resolved = script.resolve_player_unit(unit, {}, None, "Alex")
        self.assertEqual(resolved["choices"], ["あい", "うえ"])
        self.assertEqual(resolved["controls"], ["71"])


if __name__ == "__main__":
    unittest.main()
