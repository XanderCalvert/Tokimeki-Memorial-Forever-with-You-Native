import io
import json
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
TOOLS = ROOT / "tools"
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import calendar as calendar_mod
import disc
import host
import player
import save
import session
import stats as stats_mod

REV4_CUE = (
    ROOT
    / "source"
    / "japan-rev4"
    / "Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
)

# Placeholder tables: made-up names, with the rule shapes the dump uses.
TABLES = {
    "defaults": {"surname": ["Sur"], "given_name": ["Giv"], "nickname": ["Nick"]},
    "blood_index": [1, 4, 3, 2, 3, 1, 2, 2, 2, 3, 3, 4, 3, 2, 3, 1],
    "blood_rows": [[45, 10, 10], [50, 20, 0], [50, 25, 0], [55, 25, 0]],
    "special": [({"nickname": "Lucky"}, 573), ({"surname": "Up", "nickname": "Lucky"}, 0)],
}


def make_game(**names) -> dict:
    profile = player.make_profile(TABLES, random.Random(1), **names)
    return {
        "date": calendar_mod.start_date(),
        "stats": player.start_stats(TABLES, profile),
        "club_index": 0,
        "condition": 0,
        "profile": profile,
        "girls": [
            {"id": index, "field_1c2": 50, "field_1be": 0, "field_1c6": 0} for index in range(16)
        ],
    }


class PlayerTests(unittest.TestCase):
    def test_blank_fields_take_defaults_and_rolls_stay_in_range(self) -> None:
        for seed in range(200):
            profile = player.make_profile(TABLES, random.Random(seed), surname="\u3000 ")
            self.assertEqual(profile["surname"], "Sur")
            self.assertIn(profile["blood"], ("A", "B", "AB"))
            player.check_profile(profile)

    def test_names_can_pass_the_original_cell_limit(self) -> None:
        profile = player.make_profile(
            TABLES, random.Random(1), surname="Featherstonehaugh", given_name="Mary Ann"
        )
        self.assertEqual(profile["surname"], "Featherstonehaugh")
        self.assertEqual(profile["given_name"], "Mary Ann")

    def test_birthday_is_checked(self) -> None:
        self.assertEqual(player.parse_birthday("02-28"), (2, 28))
        for text in ("02-29", "13-01", "00-10", "04-31", "soon", "1-2-3"):
            with self.assertRaises(player.PlayerError):
                player.parse_birthday(text)

    def test_shiori_fields_follow_both_blood_types(self) -> None:
        profile = player.make_profile(
            TABLES, random.Random(1), blood="A", shiori_blood="O", shiori_birthday=(3, 13)
        )
        start = player.shiori_start(TABLES, profile)
        self.assertEqual((start["field_1c2"], start["field_1be"], start["field_1c6"]), (50, 25, 0))
        self.assertEqual(start["cycle"], 9)

    def test_later_special_name_wins(self) -> None:
        lucky = make_game(nickname="Lucky")
        self.assertEqual(stats_mod.displayed(lucky["stats"]), [573] * 9)
        both = make_game(surname="Up", nickname="Lucky")
        self.assertEqual(stats_mod.displayed(both["stats"]), [0] * 9)


class SaveTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.saves = self.root / "saves"
        self.dump = self.root / "dump" / "game.cue"

    def write(self, slot: int = 1, **names) -> Path:
        return save.write_save(self.saves, slot, make_game(**names), "japan-rev4", self.dump)

    def test_round_trip_keeps_fractional_stats(self) -> None:
        game = make_game(surname="Alex")
        game["stats"][1] += 15 << 12
        save.write_save(self.saves, 2, game, "japan-rev4", self.dump)
        payload = save.read_save(self.saves, 2, "japan-rev4")
        for key in ("date", "stats", "profile", "girls"):
            self.assertEqual(payload[key], game[key])
        self.assertEqual(
            save.list_saves(self.saves, "japan-rev4"),
            [{"slot": 2, "date": "95-04-04", "name": "Alex Giv", "nickname": "Nick"}],
        )

    def test_bad_slots_and_dump_folder_are_refused(self) -> None:
        for slot in (0, 16):
            with self.assertRaises(save.SaveError):
                self.write(slot)
        with self.assertRaises(save.SaveError):
            save.write_save(self.dump.parent / "saves", 1, make_game(), "japan-rev4", self.dump)
        with self.assertRaises(save.SaveError):
            save.read_save(self.saves, 1, "japan-rev4")

    def test_broken_or_foreign_saves_are_refused_and_listed(self) -> None:
        path = self.write()
        with self.assertRaises(save.SaveError):
            save.read_save(self.saves, 1, "japan-rev1")
        good = json.loads(path.read_text(encoding="utf-8"))
        broken = [
            "{",
            "[]",
            json.dumps({**good, "schema_version": 2}),
            json.dumps({**good, "stats": [1]}),
            json.dumps({**good, "stats": [-1] * 9}),
            json.dumps({**good, "date": {**good["date"], "month": 13}}),
            json.dumps({**good, "girls": []}),
            json.dumps({**good, "profile": {**good["profile"], "blood": "C"}}),
        ]
        for text in broken:
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(save.SaveError, msg=text[:40]):
                save.read_save(self.saves, 1, "japan-rev4")
            self.assertIn("error", save.list_saves(self.saves, "japan-rev4")[0])

    def test_failed_save_keeps_the_previous_one(self) -> None:
        path = self.write()
        before = path.read_bytes()
        game = make_game()
        game["profile"] = None
        with self.assertRaises(save.SaveError):
            save.write_save(self.saves, 1, game, "japan-rev4", self.dump)
        self.assertEqual(path.read_bytes(), before)


@unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
class Rev4SaveTests(unittest.TestCase):
    def test_dump_tables_have_the_confirmed_shape(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            tables = player.load_tables(image)
        self.assertEqual({key: len(pool) for key, pool in tables["defaults"].items()},
                         {"surname": 15, "given_name": 15, "nickname": 15})
        self.assertTrue(all(all(pool) for pool in tables["defaults"].values()))
        self.assertEqual(tables["blood_index"], TABLES["blood_index"])
        self.assertEqual(tables["blood_rows"], TABLES["blood_rows"])
        self.assertEqual([value for _, value in tables["special"]], [573, 0, 999])

    def test_name_save_quit_and_continue(self) -> None:
        base = ["--dump", str(REV4_CUE), "--hub", "--headless"]
        with tempfile.TemporaryDirectory() as folder:
            where = ["--save-dir", folder]
            first, second = io.StringIO(), io.StringIO()
            with redirect_stdout(first):
                code = host.main(
                    base + where
                    + ["--surname", "Alexander", "--given-name", "Smith", "--nickname", "Al"]
                    + ["--blood", "A", "--shiori-blood", "A", "--seed", "1", "--save", "3"]
                    + ["--command", "rest"] * 4
                )
            self.assertEqual(code, 0)
            with redirect_stdout(second):
                self.assertEqual(host.main(base + where + ["--load", "3"]), 0)
            loaded = session.load_hub(REV4_CUE, load_slot=3, save_dir=Path(folder))

        def state(text: str) -> list[str]:
            keys = ("hub_date", "hub_weekday", "hub_holiday", "hub_prompt", "hub_stat", "player", "shiori")
            return [line for line in text.splitlines() if line.startswith(keys)]

        self.assertEqual(state(first.getvalue()), state(second.getvalue()))
        self.assertIn("hub_date: 95-04-08", second.getvalue())
        self.assertIn("player: Alexander Smith (Al)", second.getvalue())
        self.assertIn("dump_unchanged: yes", second.getvalue())
        self.assertEqual(loaded["game"]["girls"][0]["field_1c2"], 45)
        self.assertEqual(loaded["hub"]["save_labels"]["save"]["text"], "Save")

    def test_empty_slot_and_unnamed_save_report_errors(self) -> None:
        base = ["--dump", str(REV4_CUE), "--hub", "--headless"]
        with tempfile.TemporaryDirectory() as folder:
            for extra in (["--load", "1"], ["--save", "1"]):
                errors = io.StringIO()
                with redirect_stderr(errors), redirect_stdout(io.StringIO()):
                    code = host.main(base + ["--save-dir", folder] + extra)
                self.assertNotEqual(code, 0)
                self.assertIn("error:", errors.getvalue())
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
