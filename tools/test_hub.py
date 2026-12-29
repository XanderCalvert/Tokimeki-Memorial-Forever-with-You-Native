import hashlib
import io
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

import calendar as calendar_mod
import disc
import host
import hub
import session
import stats as stats_mod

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


class CalendarTests(unittest.TestCase):
    def test_start_date_is_april_fourth_tuesday(self) -> None:
        date = calendar_mod.start_date()
        self.assertEqual(calendar_mod.format_date(date), "95-04-04")
        self.assertEqual(date["weekday"], 1)
        self.assertEqual(calendar_mod.weekday_key(date["weekday"]), "fire")
        self.assertFalse(calendar_mod.is_holiday(date["weekday"]))

    def test_day_advance_wraps_months_and_weekdays(self) -> None:
        date = calendar_mod.start_date()
        date = calendar_mod.advance(date)
        self.assertEqual(calendar_mod.format_date(date), "95-04-05")
        self.assertEqual(date["weekday"], 2)
        self.assertEqual(date["elapsed"], 1)
        date = {
            "year": 95,
            "month": 4,
            "day": 30,
            "weekday": 6,
            "elapsed": 26,
        }
        date = calendar_mod.advance(date)
        self.assertEqual(calendar_mod.format_date(date), "95-05-01")
        self.assertEqual(date["weekday"], 0)

    def test_february_uses_1996_leap_year(self) -> None:
        self.assertEqual(calendar_mod.month_length(95, 2), 28)
        self.assertEqual(calendar_mod.month_length(96, 2), 29)
        date = calendar_mod.advance(
            {"year": 95, "month": 2, "day": 28, "weekday": 1, "elapsed": 0}
        )
        self.assertEqual(calendar_mod.format_date(date), "95-03-01")
        date = calendar_mod.advance(
            {"year": 96, "month": 2, "day": 28, "weekday": 2, "elapsed": 0}
        )
        self.assertEqual(calendar_mod.format_date(date), "96-02-29")
        date = calendar_mod.advance(date)
        self.assertEqual(calendar_mod.format_date(date), "96-03-01")

    def test_year_wraps_after_december(self) -> None:
        date = calendar_mod.advance(
            {"year": 96, "month": 12, "day": 31, "weekday": 1, "elapsed": 0}
        )
        self.assertEqual(calendar_mod.format_date(date), "97-01-01")
        self.assertEqual(date["weekday"], 2)

    def test_saturday_and_sunday_are_holidays(self) -> None:
        self.assertTrue(calendar_mod.is_holiday(5))
        self.assertTrue(calendar_mod.is_holiday(6))
        self.assertFalse(calendar_mod.is_holiday(4))

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_calendar_file_marks_the_three_sports_days(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            table = calendar_mod.load_day_types(image)
        found = []
        date = calendar_mod.start_date()
        for _ in range(1100):
            if calendar_mod.is_sports_day(table, date):
                found.append((calendar_mod.format_date(date), date["weekday"]))
            date = calendar_mod.advance(date)
            if date["year"] == 98 and date["month"] == 3:
                break
        self.assertEqual(
            found,
            [("95-06-03", 5), ("96-06-01", 5), ("97-06-07", 5)],
        )


class StatMathTests(unittest.TestCase):
    def test_start_stats_match_dump_halfwords(self) -> None:
        shown = stats_mod.displayed(stats_mod.start_stats())
        self.assertEqual(shown, [100, 40, 40, 40, 40, 32, 60, 5, 0])

    def test_towards_zero_division_matches_mips(self) -> None:
        self.assertEqual(stats_mod.towards_zero_div(7, 2), 3)
        self.assertEqual(stats_mod.towards_zero_div(-7, 2), -3)


class Rev4HubTests(unittest.TestCase):
    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_dump_command_tables_and_weekday_humanities(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            tables = stats_mod.load_tables(image)
        self.assertEqual(
            tables["commands"][0], [-12, 15, 1, 1, -6, 4, -4, -1, 12]
        )
        self.assertEqual(
            tables["commands"][7], [49, 0, 0, 0, 0, -10, -12, -1, -47]
        )
        self.assertEqual(tables["commands"][4], [0, 0, 0, 0, 0, 0, 0, 0, 0])
        self.assertEqual(tables["clubs"][0], [-12, 12, 4, 2, 0, 1, -4, -1, 18])
        updated = stats_mod.apply_command(
            stats_mod.start_stats(),
            tables,
            0,
            holiday=False,
            fail_flag=0,
        )
        shown = stats_mod.displayed(updated)
        self.assertEqual(shown[0], 99)
        self.assertEqual(shown[1], 40)
        self.assertEqual(updated[1], (40 << 16) + 15 * (1 << 12))
        holiday = stats_mod.apply_command(
            stats_mod.start_stats(),
            tables,
            0,
            holiday=True,
            fail_flag=0,
        )
        self.assertEqual(stats_mod.displayed(holiday)[1], 43)
        failed = stats_mod.apply_command(
            stats_mod.start_stats(),
            tables,
            0,
            holiday=False,
            fail_flag=1,
        )
        self.assertEqual(failed[1], (40 << 16) + 15 * ((1 << 12) // 2))

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_new_game_hub_uses_dump_date_stats_and_dictionary(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        loaded = session.load_hub(REV4_CUE, seed=1)
        self.assertEqual(loaded["hub"]["date"], "95-04-04")
        self.assertEqual(loaded["hub"]["weekday_key"], "fire")
        self.assertEqual(loaded["hub"]["stats"]["condition"], 100)
        self.assertEqual(loaded["hub"]["stats"]["humanities"], 40)
        self.assertEqual(loaded["hub"]["stats"]["stress"], 0)
        self.assertEqual(loaded["graphics"]["date"], "95-04-04")
        self.assertEqual(loaded["hub"]["prompt"]["language"], "en")
        self.assertEqual(
            loaded["hub"]["prompt"]["text"], "What shall I do from tomorrow?"
        )
        self.assertEqual(loaded["hub"]["stat_labels"]["condition"]["text"], "Condition")
        self.assertFalse(loaded["hub"]["prompt"]["fallback"])
        self.assertTrue(loaded["dump_unchanged"])
        session.apply_hub_commands(loaded, ["rest"])
        self.assertEqual(loaded["hub"]["date"], "95-04-05")
        self.assertEqual(loaded["hub"]["weekday_key"], "water")
        self.assertEqual(loaded["hub"]["last_command"], "rest")
        self.assertGreaterEqual(loaded["hub"]["stats"]["condition"], 100)
        self.assertEqual(loaded["graphics"]["date"], "95-04-05")
        self.assertEqual(sha1_file(track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_missing_dictionary_falls_back_to_japanese(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            loaded = session.load_hub(REV4_CUE, Path(folder), seed=1)
        self.assertEqual(loaded["hub"]["prompt"]["language"], "ja")
        self.assertTrue(loaded["hub"]["prompt"]["fallback"])
        self.assertEqual(loaded["hub"]["prompt"]["id"], "bc98f14459dce34c")

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_saturday_uses_holiday_prompt(self) -> None:
        loaded = session.load_hub(REV4_CUE, seed=1)
        session.apply_hub_commands(loaded, ["rest"] * 4)
        self.assertEqual(loaded["hub"]["date"], "95-04-08")
        self.assertEqual(loaded["hub"]["weekday_key"], "earth")
        self.assertTrue(loaded["hub"]["holiday"])
        self.assertEqual(
            loaded["hub"]["prompt"]["text"], "What shall I do today?"
        )

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_headless_hub_prints_live_state(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--hub",
                    "--command",
                    "humanities",
                    "--seed",
                    "1",
                    "--headless",
                ]
            )
        self.assertEqual(code, 0)
        output = buffer.getvalue()
        self.assertIn("hub_date: 95-04-05", output)
        self.assertIn("hub_command: humanities", output)
        self.assertIn("hub_prompt_language: en", output)
        self.assertIn("dump_unchanged: yes", output)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_hub_starts_sports_day_on_the_calendar_day(self) -> None:
        loaded = session.load_hub(REV4_CUE, seed=1)
        session.apply_hub_commands(loaded, ["rest"] * 60)
        self.assertEqual(loaded["hub"]["date"], "95-06-03")
        self.assertEqual(loaded["hub"]["weekday_key"], "earth")
        self.assertTrue(loaded["hub"]["sports_day"])
        with self.assertRaises(hub.HubError):
            session.apply_hub_commands(loaded, ["rest"])
        played = session.start_hub_sports_day(loaded)
        self.assertEqual(played["minigame"]["id"], "sports-day")
        self.assertEqual(played["minigame"]["overlay"], "/CDROM/EXEDIR/TAIIKU.EXN")
        self.assertEqual(played["sports"], loaded["hub"]["stats"]["sports"])
        self.assertEqual(played["hub_date"], "95-06-03")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--hub",
                    *(["--command", "rest"] * 60),
                    "--seed",
                    "1",
                    "--headless",
                ]
            )
        self.assertEqual(code, 0)
        output = buffer.getvalue()
        self.assertIn("hub_date: 95-06-03", output)
        self.assertIn("hub_sports_day: yes", output)
        self.assertIn("minigame: sports-day", output)
        self.assertIn("hub_date_after_sports_day: 95-06-04", output)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_unknown_command_is_refused(self) -> None:
        loaded = session.load_hub(REV4_CUE, seed=1)
        with self.assertRaises(hub.HubError):
            session.apply_hub_commands(loaded, ["dance"])


if __name__ == "__main__":
    unittest.main()
