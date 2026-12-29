import hashlib
import io
import struct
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

import dance
import disc
import festival
import fortune
import goldfish
import host
import minigame
import rensyu
import rpg_battle
import serifu
import session
import shooting
import stats
import taco
import taiiku
import tama
import twinbee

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


class Rev4MinigameTests(unittest.TestCase):
    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_catalogue_loads_dump_minigame_files(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            games = minigame.catalogue(image)
        ids = [game["id"] for game in games]
        self.assertEqual(
            ids,
            [
                "sports-day",
                "folk-dance",
                "practice-match",
                "twinbee",
                "fortune",
                "goldfish",
                "shooting",
                "rpg-battle",
                "taco",
            ],
        )
        sports = next(game for game in games if game["id"] == "sports-day")
        self.assertEqual(sports["rules"], "spoon_scavenger_ninin_tama")
        self.assertEqual(sports["overlay_map"], "confirmed")
        self.assertTrue(all(game["rules"] != "not_confirmed" for game in games))
        practice_rules = next(game for game in games if game["id"] == "practice-match")
        self.assertEqual(practice_rules["rules"], "five_club_matches")
        taco = next(game for game in games if game["id"] == "taco")
        self.assertEqual(taco["overlay_map"], "confirmed")
        practice = next(game for game in games if game["id"] == "practice-match")
        self.assertEqual(practice["overlay"], "/CDROM/EXEDIR/RENSYU.EXN")
        self.assertEqual(practice["overlay_map"], "confirmed")

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_sports_day_menu_keeps_choice_separator(self) -> None:
        dictionary = serifu.load_dictionary(ROOT / "translations" / "en-GB")
        with disc.DiscImage.open(REV4_CUE) as image:
            played = minigame.load_sports_day(image, dictionary)
            raw = image.read_file("/CDROM/TAIIKU/TAI_TX.BIN")
        menu = raw[0x30 : raw.find(b"\x00", 0x30)]
        self.assertIn(0x71, menu)
        self.assertEqual(played["prompt"]["id"], "88de5afe22907552")
        self.assertEqual(played["prompt"]["language"], "en")
        self.assertEqual(
            played["choices_a"],
            ["Spoon relay", "Scavenger hunt", "Enter a different event"],
        )
        self.assertEqual(
            played["choices_b"],
            ["Three-legged race", "Ball rolling", "Enter a different event"],
        )

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_sports_day_choice_and_japanese_fallback(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            chosen = minigame.load_sports_day(image, {}, 0, run_race=False)
            other = minigame.load_sports_day(image, {}, 2)
        self.assertTrue(chosen["prompt"]["fallback"])
        self.assertIn("スプーンリレー", chosen["choices_a"][0])
        self.assertEqual(chosen["selected"], chosen["choices_a"][0])
        self.assertEqual(other["menu"], "b")
        self.assertIn("二人三脚", other["choices_b"][0])

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_practice_twinbee_and_taco_text(self) -> None:
        dictionary = serifu.load_dictionary(ROOT / "translations" / "en-GB")
        with disc.DiscImage.open(REV4_CUE) as image:
            baseball = minigame.load_practice_match(image, dictionary, "baseball")
            soccer = minigame.load_practice_match(image, dictionary, "soccer")
            ctx = festival.Context(image, dictionary)
            ctx.say(festival.Bank(image, twinbee.BANK_PATH, twinbee.GROUPS, twinbee.KINDS), 0)
            shooter = taco.Taco(festival.Context(image, dictionary))
            labels = [shooter.labels[a] for a in (*taco.MENU, *taco.ENDINGS) if shooter.text(a)]
        self.assertEqual(baseball["overlay"], "/CDROM/EXEDIR/RENSYU.EXN")
        self.assertEqual(baseball["overlay_map"], "confirmed")
        self.assertEqual(baseball["lines"][0]["id"], "fcf096537d9fd4d9")
        self.assertIn("baseball", baseball["lines"][0]["text"].lower())
        self.assertEqual(soccer["lines"][0]["id"], "740690ffb0ddb35e")
        self.assertEqual(baseball["rules"], "five_club_matches")
        self.assertTrue(baseball["match"]["finished"])
        self.assertFalse(baseball["match"]["won"])
        self.assertEqual(baseball["match"]["tier"], 1)
        self.assertEqual(baseball["match"]["guts"], 15)
        self.assertEqual(baseball["match"]["stress"], 10)
        self.assertEqual([line["group"] for line in soccer["lines"]], [1, 5, 16, 18, 30])
        self.assertEqual(ctx.lines[1]["id"], "67a5f1f0f9af8a89")
        self.assertIn("four bosses", ctx.lines[1]["text"])
        self.assertEqual(labels[0]["text"], "GAME START")
        self.assertEqual(labels[-1]["text"], "GAME OVER")
        self.assertTrue(all(line["language"] == "en" for line in labels))

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_host_headless_minigame_leaves_dump_unchanged(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        loaded = session.load_minigame(REV4_CUE, name="sports-day", choice=1)
        self.assertEqual(loaded["minigame"]["selected"], "Scavenger hunt")
        self.assertTrue(loaded["minigame"]["race"]["finished"])
        self.assertEqual(loaded["minigame"]["race"]["gain"], 256)
        self.assertTrue(loaded["dump_unchanged"])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--minigame",
                    "twinbee",
                    "--headless",
                ]
            )
        self.assertEqual(code, 0)
        output = buffer.getvalue()
        self.assertIn("minigame: twinbee", output)
        self.assertIn("minigame_rules: twinbee_time_attack", output)
        self.assertIn("minigame_finished: yes", output)
        scavenger = io.StringIO()
        with redirect_stdout(scavenger):
            code = host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--minigame",
                    "sports-day",
                    "--choice",
                    "1",
                    "--headless",
                ]
            )
        self.assertEqual(code, 0)
        scavenger_out = scavenger.getvalue()
        self.assertIn("minigame_selected: Scavenger hunt", scavenger_out)
        self.assertIn("minigame_rules: scavenger_intro_borrow_return_results", scavenger_out)
        self.assertIn("minigame_intro_finished: yes", scavenger_out)
        self.assertIn("minigame_borrow_finished: yes", scavenger_out)
        self.assertIn("minigame_return_finished: yes", scavenger_out)
        self.assertIn("minigame_results_finished: yes", scavenger_out)
        self.assertIn("minigame_aftermath_finished: yes", scavenger_out)
        self.assertIn("minigame_result_girl: 0", scavenger_out)
        self.assertIn("minigame_result_1c2: 51", scavenger_out)
        self.assertIn("minigame_race_rank: 3,2,1,4", scavenger_out)
        self.assertIn("minigame_result_1be: 0", scavenger_out)
        self.assertIn("minigame_race_finished: yes", scavenger_out)
        self.assertIn("dump_unchanged: yes", scavenger_out)
        spoon = io.StringIO()
        with redirect_stdout(spoon):
            code = host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--minigame",
                    "sports-day",
                    "--choice",
                    "0",
                    "--headless",
                ]
            )
        self.assertEqual(code, 0)
        spoon_out = spoon.getvalue()
        self.assertIn("minigame_selected: Spoon relay", spoon_out)
        self.assertIn("minigame_rules: spoon_run", spoon_out)
        self.assertIn("minigame_race_finished: yes", spoon_out)
        self.assertIn("four bosses", output)
        self.assertIn("dump_unchanged: yes", output)
        with tempfile.TemporaryDirectory() as folder:
            fallback = session.load_minigame(
                REV4_CUE, Path(folder), name="sports-day"
            )
        self.assertEqual(fallback["minigame"]["prompt"]["language"], "ja")
        self.assertEqual(sha1_file(track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_unknown_minigame_is_refused(self) -> None:
        with self.assertRaises(minigame.MinigameError):
            session.load_minigame(REV4_CUE, name="not-a-game")

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_scavenger_tables_and_mash_finish(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = taiiku.load_overlay(image)
            mashed = taiiku.run_scavenger(image, mash_every=8)
            idle = taiiku.run_scavenger(
                image, mash_every=0, max_frames=400, auto_borrow=False
            )
            borrow = taiiku.run_borrow()
            borrow_idle = taiiku.run_borrow(auto=False, max_frames=400)
        self.assertEqual(taiiku.read_words(overlay, taiiku.CPU_ACCEL_ADDR, 3), [0x1C00, 0x2000, 0x1800])
        self.assertEqual(taiiku.read_words(overlay, taiiku.CPU_VMAX_ADDR, 3), [0x1E000, 0x1F000, 0x1C000])
        self.assertEqual(taiiku.read_halfs(overlay, taiiku.CPU_THRESH_ADDR, 3), [624, 624, 624])
        self.assertEqual(taiiku.read_halfs(overlay, taiiku.GOAL_TBL_ADDR, 4), [5120, 5120, 5104, 112])
        self.assertEqual(taiiku.kari_gain(40), (256, 0x18000))
        self.assertEqual(taiiku.kari_pickup_slot(-150, -40), 0)
        self.assertTrue(borrow["finished"])
        self.assertTrue(borrow["picked"])
        self.assertFalse(borrow_idle["finished"])
        self.assertTrue(mashed["finished"])
        self.assertTrue(mashed["intro_finished"])
        self.assertTrue(mashed["borrow_finished"])
        self.assertTrue(mashed["return_finished"])
        self.assertTrue(mashed["results_finished"])
        self.assertTrue(mashed["aftermath_finished"])
        self.assertEqual(mashed["flag_94dc"], 255)
        self.assertEqual(mashed["flag_94ec"], 10)
        self.assertEqual([mashed["flag_94e0"], mashed["flag_94e1"]], mashed["rank"][:2])
        self.assertEqual(mashed["result_girl"], 0)
        self.assertEqual(mashed["girl_1c2"], 51)
        self.assertEqual(mashed["girl_1be"], [0] * 13)
        self.assertEqual(taiiku.read_words(overlay, taiiku.RESULT_GIRL_ADDR, 12)[10], 0)
        self.assertEqual(taiiku.read_halfs(overlay, taiiku.RESULT_MAP_ADDR, 1), [10])
        self.assertIn(1, mashed["rank"])
        self.assertFalse(idle["finished"])
        self.assertFalse(idle["results_finished"])
        self.assertFalse(idle["intro_finished"])
        self.assertFalse(idle["borrow_finished"])
        self.assertEqual(idle["scroll"], 0)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_spoon_tables_and_mash_finish(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = taiiku.load_overlay(image)
            mashed = taiiku.run_spoon(image, mash_every=8)
            idle = taiiku.run_spoon(image, mash_every=0, max_frames=400)
            chosen = minigame.load_sports_day(image, serifu.load_dictionary(ROOT / "translations" / "en-GB"), 0)
        self.assertEqual(taiiku.read_words(overlay, taiiku.SPOON_CPU_ACCEL_ADDR, 3), [8192, 8704, 7680])
        self.assertEqual(taiiku.read_words(overlay, taiiku.SPOON_CPU_VMAX_ADDR, 3), [0x1E000, 0x1F000, 0x1C000])
        self.assertEqual(taiiku.read_halfs(overlay, taiiku.SPOON_GOAL_TBL_ADDR, 4), [5120, 5120, 5104, 112])
        self.assertEqual(taiiku.read_halfs(overlay, taiiku.SPOON_POSE_NEUTRAL, 8), [3, 2, 0, 1, 2, 4, 5, 6])
        self.assertTrue(mashed["finished"])
        self.assertIn(1, mashed["rank"])
        self.assertFalse(idle["finished"])
        self.assertEqual(idle["scroll"], 0)
        self.assertEqual(chosen["selected"], "Spoon relay")
        self.assertEqual(chosen["rules"], "spoon_run")
        self.assertTrue(chosen["race"]["finished"])

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_ninin_tables_and_step_finish(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = taiiku.load_overlay(image)
            played = taiiku.run_ninin(image, mash_every=8)
            idle_race = taiiku.NininRace(overlay, 40)
            while not idle_race.finished and idle_race.frames < 400:
                idle_race.tick(0)
            chosen = minigame.load_sports_day(
                image,
                serifu.load_dictionary(ROOT / "translations" / "en-GB"),
                2,
                event=0,
            )
        self.assertEqual(taiiku.ninin_gain(40), (9, 13312, 0x1A000))
        self.assertEqual(taiiku.read_halfs(overlay, taiiku.NININ_GOAL_ADDR, 4), [1728, 1728, 1712, 112])
        self.assertEqual(taiiku.read_words(overlay, taiiku.NININ_CPU_ACCEL_ADDR, 3), [16128, 16384, 15872])
        self.assertEqual(taiiku.read_words(overlay, taiiku.NININ_CPU_VMAX_ADDR, 3), [118784, 126976, 110592])
        self.assertEqual(taiiku.read_halfs(overlay, taiiku.NININ_CPU_RAND_ADDR, 3), [240, 236, 244])
        self.assertTrue(played["finished"])
        self.assertIn(1, played["rank"])
        self.assertFalse(idle_race.finished)
        self.assertEqual(chosen["selected"], "Three-legged race")
        self.assertEqual(chosen["rules"], "ninin_run")
        self.assertTrue(chosen["race"]["finished"])

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_host_headless_three_legged_leaves_dump_unchanged(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--minigame",
                    "sports-day",
                    "--choice",
                    "2",
                    "--event",
                    "0",
                    "--headless",
                ]
            )
        self.assertEqual(code, 0)
        output = buffer.getvalue()
        self.assertIn("minigame_selected: Three-legged race", output)
        self.assertIn("minigame_rules: ninin_run", output)
        self.assertIn("minigame_race_finished: yes", output)
        self.assertIn("dump_unchanged: yes", output)
        self.assertEqual(sha1_file(track1), before)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_tama_tables_and_steer_finish(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = taiiku.load_overlay(image)
            table = tama.load_rsin_table(image)
            played = tama.run_tama(image)
            idle = tama.run_tama(image, mash_every=0, max_frames=400, auto=False)
            chosen = minigame.load_sports_day(
                image,
                serifu.load_dictionary(ROOT / "translations" / "en-GB"),
                2,
                event=1,
            )
        self.assertEqual(tama.vmax_for(40), 0x10000)
        self.assertEqual(table[0], 0)
        self.assertEqual(table[512], 2896)
        self.assertEqual(table[1024], 4096)
        self.assertEqual(struct.unpack_from("<I", overlay, 0x6F0C)[0], 0x3406BA1E)
        self.assertTrue(played["finished"])
        self.assertIn(0, played["rank"])
        self.assertFalse(idle["finished"])
        self.assertEqual(chosen["selected"], "Ball rolling")
        self.assertEqual(chosen["rules"], "tama_run")
        self.assertTrue(chosen["race"]["finished"])

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_host_headless_ball_rolling_leaves_dump_unchanged(self) -> None:
        track1 = REV4_CUE.with_name(
            "Tokimeki Memorial - Forever with You (Japan) (Rev 4) (Track 1).bin"
        )
        before = sha1_file(track1)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = host.main(
                [
                    "--dump",
                    str(REV4_CUE),
                    "--minigame",
                    "sports-day",
                    "--choice",
                    "2",
                    "--event",
                    "1",
                    "--headless",
                ]
            )
        self.assertEqual(code, 0)
        output = buffer.getvalue()
        self.assertIn("minigame_selected: Ball rolling", output)
        self.assertIn("minigame_rules: tama_run", output)
        self.assertIn("minigame_race_finished: yes", output)
        self.assertIn("dump_unchanged: yes", output)
        self.assertEqual(sha1_file(track1), before)


    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_ball_rolling_finishes_with_every_partner(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = taiiku.load_overlay(image)
            table = tama.load_rsin_table(image)
        for partner in range(tama.PARTNER_COUNT):
            with self.subTest(partner=partner):
                girls = taiiku.new_game_girls()
                for girl in girls:
                    girl["eligible"] = True
                race = tama.TamaRace(overlay, table, 40, 0, partner, girls)
                while not race.finished and race.frames < taiiku.MAX_FRAMES:
                    race.tick(*tama.auto_pad(race))
                self.assertTrue(race.finished)
                self.assertEqual(sorted(race.snapshot()["rank"]), [0, 1, 2, 3])
        with self.assertRaises(taiiku.TaiikuError):
            tama.TamaRace(overlay, table, partner=1)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_ball_off_the_course_puts_the_team_back(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = taiiku.load_overlay(image)
            table = tama.load_rsin_table(image)
        girls = taiiku.new_game_girls()
        girls[5]["eligible"] = True
        race = tama.TamaRace(overlay, table, partner=5, girls=girls)
        while not race.falls and race.frames < 4000:
            race.tick(*tama.auto_pad(race))
        self.assertEqual(race.falls, 1)
        self.assertNotEqual(race.rail, 0)
        while race.rail and race.frames < 6000:
            race.tick()
        self.assertEqual((race.rail, race.x, race.y, race.ball_x), (0, 32, 48, 0))

    def test_placing_rewards_match_the_dump_tables(self) -> None:
        girls = taiiku.new_game_girls()
        taiiku.apply_placing(girls, 1, taiiku.PAIR_REWARDS, partner=0)
        self.assertEqual(girls[0]["field_1be"], 6)
        self.assertEqual(girls[0]["field_1c2"], taiiku.GIRL_1C2_START + 10)
        self.assertEqual([girl["field_1be"] for girl in girls[1:14]], [4] * 12 + [0])
        taiiku.apply_placing(girls, 2, taiiku.SPOON_REWARDS)
        self.assertEqual(girls[12]["field_1be"], 7)
        taiiku.apply_placing(girls, 3, taiiku.PAIR_REWARDS, partner=0)
        self.assertEqual(girls[12]["field_1be"], 7)

    def test_condition_halves_sports_in_every_event(self) -> None:
        for bit in (1, 2, 3):
            self.assertEqual(taiiku.kari_gain(160, bit), taiiku.kari_gain(80))
            self.assertEqual(taiiku.ninin_gain(200, bit), taiiku.ninin_gain(100))
            self.assertEqual(tama.vmax_for(160, bit), tama.vmax_for(80))
        self.assertEqual(taiiku.kari_gain(160, 4), taiiku.kari_gain(160))

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_spoon_ball_drops_without_balance(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            steady = taiiku.run_spoon(image)
            careless = taiiku.run_spoon(image, auto=False)
        self.assertEqual(steady["drops"][0], 0)
        self.assertGreater(careless["drops"][0], 0)
        self.assertTrue(careless["finished"])
        self.assertGreater(careless["frames"], steady["frames"])

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_three_legged_wrong_foot_stumbles(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = taiiku.load_overlay(image)

        def frames(pad_for) -> int:
            race = taiiku.NininRace(overlay, 200)
            while not race.finished and race.frames < taiiku.MAX_FRAMES:
                race.tick(pad_for(race))
            return race.frames

        clean = frames(taiiku.ninin_auto_pad)
        both = frames(
            lambda race: taiiku.PAD_MASK_5 | taiiku.PAD_MASK_A
            if taiiku.ninin_auto_pad(race)
            else 0
        )
        self.assertLess(clean, 1500)
        self.assertGreater(both, clean * 2)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_scavenger_rivals_stop_to_borrow_and_bonus_applies(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = taiiku.load_overlay(image)
            strong = taiiku.run_scavenger(image, sports=200)
        self.assertEqual(taiiku.read_halfs(overlay, taiiku.CPU_WAIT_ADDR, 3), [90, 60, 120])
        self.assertEqual(taiiku.read_words(overlay, taiiku.BORROW_VMAX_ADDR, 11)[7], 0x800)
        self.assertEqual(taiiku.read_words(overlay, taiiku.BORROW_VMAX_ADDR, 11)[0], -0x5800)
        self.assertEqual(taiiku.read_words(overlay, taiiku.BORROW_GAIN_ADDR, 11)[7], 0x500)
        self.assertEqual(strong["rank"][0], 1)
        self.assertEqual(strong["girl_1be"], [6] * 13)
        race = taiiku.KariRace(overlay)
        stopped = 0
        for _ in range(3000):
            race.tick()
            stopped += race.runners[1].cue
        self.assertGreater(stopped, 90 + 60 + taiiku.BORROW_RETURN_FRAMES)
        self.assertEqual([runner.active for runner in race.runners], [0, 1, 1, 1])

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_sports_day_reads_and_updates_a_save(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            saves = Path(folder)
            hub = session.load_hub(
                REV4_CUE, save_dir=saves, names={"surname": "Alex", "given_name": "Sam", "nickname": "Al"}
            )
            before = [dict(girl) for girl in hub["game"]["girls"]]
            session.save_hub(hub, 3)
            played = session.load_minigame(
                REV4_CUE, name="sports-day", choice=2, event=0, load_slot=3, save_dir=saves
            )
            rewards = played["minigame"]["race"]["rewards"]
            self.assertGreater(rewards["all_1be"], 0)
            session.save_minigame(played, 4)
            after = session.load_hub(REV4_CUE, load_slot=4, save_dir=saves)
            kept = session.load_hub(REV4_CUE, load_slot=3, save_dir=saves)
        girls = after["game"]["girls"]
        self.assertEqual(
            girls[0]["field_1c2"], before[0]["field_1c2"] + rewards["partner_1c2"]
        )
        self.assertEqual(girls[5]["field_1be"], before[5]["field_1be"] + rewards["all_1be"])
        self.assertEqual(kept["game"]["girls"][5]["field_1be"], before[5]["field_1be"])
        unsaved = session.load_minigame(REV4_CUE, name="sports-day", run_race=False)
        with self.assertRaises(session.HostError):
            session.save_minigame(unsaved, 1)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_five_club_practice_matches_finish(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            overlay = rensyu.load_overlay(image)
            self.assertEqual(rensyu.read_thresholds(overlay), [30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330])
            for name, club, slot, bank, lba, sectors in rensyu.CLUBS:
                image.read_file(bank)
                girls = taiiku.new_game_girls()
                lost = rensyu.play_match(overlay, name, girls=girls, seed=1)
                self.assertEqual(lost["club_nibble"], club)
                self.assertEqual(lost["slot"], slot)
                self.assertEqual(lost["lba"], lba)
                self.assertEqual(lost["sectors"], sectors)
                self.assertTrue(lost["finished"])
                self.assertFalse(lost["won"])
                self.assertEqual(lost["tier"], 1)
                self.assertEqual(lost["guts"], 15)
                self.assertEqual(lost["stress"], 10)
                self.assertEqual(girls[0]["field_1be"], 0)
                records = rensyu.new_game_records()
                records[club]["strength"] = 30
                won_girls = taiiku.new_game_girls()
                won = rensyu.play_match(overlay, name, records=records, girls=won_girls, seed=1)
                self.assertTrue(won["won"])
                self.assertEqual(won["tier"], 3)
                self.assertEqual(won["wins_after"], 1)
                self.assertEqual([girl["field_1be"] for girl in won_girls[:13]], [2] * 13)
                self.assertEqual(won_girls[13]["field_1be"], 0)
                self.assertEqual(won["groups"], [slot, 5, 16, 17, 33])
                if club == 9:
                    self.assertEqual((lost["beats"], won["beats"]), ([0], [1]))
                else:
                    self.assertEqual((won["beats"][4], lost["beats"][4]), (1, 0))
            capped = rensyu.play_match(overlay, "baseball", guts=995, stress=999)
            self.assertEqual((capped["guts"], capped["stress_delta"]), (999, 0))
            strong = minigame.load_minigame(image, {}, "practice-match", event=60)
            self.assertTrue(strong["match"]["won"])
            self.assertEqual(strong["lines"][-1]["group"], 36)
        output = io.StringIO()
        with redirect_stdout(output):
            code = host.main(["--dump", str(REV4_CUE), "--minigame", "practice-match", "--club", "swim", "--headless"])
        self.assertEqual(code, 0)
        text = output.getvalue()
        self.assertIn("minigame_club: swim", text)
        self.assertIn("minigame_finished: yes", text)
        self.assertIn("minigame_won: no", text)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_practice_match_updates_a_save(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            saves = Path(folder)
            hub = session.load_hub(
                REV4_CUE, save_dir=saves, names={"surname": "Alex", "given_name": "Sam", "nickname": "Al"}
            )
            session.save_hub(hub, 3)
            played = session.load_minigame(
                REV4_CUE, name="practice-match", club="baseball", load_slot=3, save_dir=saves
            )
            self.assertFalse(played["minigame"]["match"]["won"])
            session.save_minigame(played, 4)
            after = session.load_hub(REV4_CUE, load_slot=4, save_dir=saves)
            kept = session.load_hub(REV4_CUE, load_slot=3, save_dir=saves)
        values = stats.displayed(after["game"]["stats"])
        self.assertEqual(values[stats.STAT_NAMES.index("guts")], 15)
        self.assertEqual(values[stats.STAT_NAMES.index("stress")], 10)
        self.assertEqual(stats.displayed(kept["game"]["stats"])[stats.STAT_NAMES.index("guts")], 5)

    def festival_context(self, image, eligible=range(11), **options) -> festival.Context:
        girls = [{**girl, "eligible": index in eligible} for index, girl in enumerate(taiiku.new_game_girls())]
        return festival.Context(image, {}, girls=girls, **options)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_folk_dance_picks_three_girls_and_finishes(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            skipped = dance.play(festival.Context(image, {}))
            self.assertTrue(skipped["summary"]["skipped"])
            self.assertEqual(skipped["lines"], [])
            ctx = self.festival_context(image, (0, 2, 5))
            self.assertEqual(ctx.relation(0), 3)
            ctx.girls[0]["field_1c2"] = 0
            self.assertEqual(ctx.relation(0), 4)
            ctx.girls[0]["field_1c2"] = 50
            played = dance.play(ctx)
            order = [int(part) for part in played["summary"]["girls"].split(",")]
            self.assertEqual(sorted(order), [0, 2, 5])
            groups = [line["group"] for line in played["lines"]]
            self.assertEqual(groups[:3], [0, 1, 2])
            self.assertEqual(groups[3], order[0] * 3 + 6)
            self.assertEqual(groups[-1], 3)
            self.assertEqual([ctx.girls[girl]["field_1c2"] for girl in order], [51, 51, 51])
            self.assertNotIn("G", played["lines"][2]["text"])
            again = self.festival_context(image, (0, 2, 5))
            again.girls[order[2]]["field_1c6"] = 76
            spoiled = dance.play(again)
            self.assertTrue(spoiled["summary"]["spoiled"])
            self.assertEqual(spoiled["lines"][-1]["group"], 4)
        output = io.StringIO()
        with redirect_stdout(output):
            code = host.main(["--dump", str(REV4_CUE), "--minigame", "folk-dance", "--girls", "0,1,2", "--headless"])
        self.assertEqual(code, 0)
        self.assertIn("minigame_skipped: no", output.getvalue())

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_twinbee_runs_four_bosses(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            ctx = self.festival_context(image)
            game = twinbee.TwinBee(ctx)
            self.assertEqual(game.hit[0], (0, -1, 3, 4))
            self.assertEqual(game.bell_kinds[5], 1)
            for _ in range(40):
                game.tick(0)
            self.assertEqual(game.ship, "safe")
            game.tick(festival.PAD_SQUARE)
            game.tick(0)
            game.tick(festival.PAD_SQUARE)
            game.tick(0)
            game.tick(festival.PAD_SQUARE)
            self.assertEqual(len(game.shots), 2)
            game.kill_ship = lambda: None
            while not game.finished and game.frame < 60000:
                game.tick(game.autopilot())
            self.assertTrue(game.cleared)
            self.assertEqual(game.result()["summary"]["bosses"], 4)
            idle = twinbee.TwinBee(self.festival_context(image))
            while not idle.finished and idle.frame < 60000:
                idle.tick(0)
            self.assertTrue(idle.finished)
            self.assertEqual(idle.stage, 0)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_fortune_reads_blood_compatibility(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            ctx = self.festival_context(image, (0, 3), choice=3)
            ctx.profile["blood"] = "A"
            ctx.profile["shiori_birthday"] = [1, 1]
            played = fortune.play(ctx)
            self.assertEqual(played["summary"]["girl"], 3)
            self.assertEqual(played["summary"]["compatibility"], "normal")
            groups = [line.get("group") for line in played["lines"] if "group" in line]
            self.assertEqual(groups, [0, 1, 2, 4])
            with self.assertRaises(festival.FestivalError):
                fortune.play(self.festival_context(image, (0,), choice=5))
            guest = self.festival_context(image, (0, 2))
            guest.profile["shiori_birthday"] = [2, 11]
            guest.event = 2
            played = fortune.play(guest)
            self.assertEqual(played["lines"][0]["group"], 1)
            self.assertEqual(played["summary"]["compatibility"], "special")
            self.assertEqual(played["lines"][-1]["group"], 6)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_goldfish_scoops_until_torn(self) -> None:
        with disc.DiscImage.open(REV4_CUE) as image:
            game = goldfish.Goldfish(self.festival_context(image))
            for fish in game.fish:
                fish.kind = 0
            fish = game.fish[0]
            fish.kind, fish.shy, fish.pace = 1, 0, 0
            fish.x = fish.y = 0
            fish.timer = 100
            for _ in range(4):
                game.tick(festival.PAD_CIRCLE)
            self.assertEqual(game.wear, 34)
            for _ in range(4):
                fish.x = fish.y = 0
                game.tick(0)
            self.assertEqual(game.caught, 1)
            self.assertEqual(game.wear, 50)
            played = goldfish.play(self.festival_context(image))
            self.assertTrue(played["finished"])
            self.assertGreater(played["summary"]["goldfish"], 0)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_shooting_gallery_grades_five_shots(self) -> None:
        self.assertEqual(shooting.grade([16] * 5, 2), 3)
        self.assertEqual(shooting.grade([23] * 5, 3), 3)
        self.assertEqual(shooting.grade([0, 1, 2, 3, 4], 0), 1)
        self.assertEqual(shooting.grade([255] * 5, 0), 4)
        with disc.DiscImage.open(REV4_CUE) as image:
            for girl in range(11):
                bank = shooting.date_bank(image, girl)
                start = 4 if girl in shooting.SHORT_DATE else 6
                self.assertEqual(bank.entries(start)[0][0], 0)
                self.assertEqual(bank.entries(start + 5)[0][0], 1)
            ctx = self.festival_context(image)
            game = shooting.Shooting(ctx)
            game.tick(festival.PAD_CIRCLE)
            self.assertEqual(game.left, 4)
            while game.shots[4].state == 1:
                game.tick(0)
            self.assertNotEqual(game.shots[4].hit, shooting.MISS)
            ctx = self.festival_context(image, partner=2)
            played = shooting.play(ctx)
            self.assertTrue(played["finished"])
            self.assertEqual(played["lines"][0]["group"], 4)
            self.assertIn(played["lines"][-1]["group"], (6, 8, 9))

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_rpg_battles_start_and_finish(self) -> None:
        records = [{"strength": 0, "mastered": False} for _ in range(12)]
        self.assertEqual(rpg_battle.club_skill(records), 255)
        records[11]["mastered"] = True
        self.assertEqual(rpg_battle.club_skill(records), 11)
        records[3]["strength"] = 10
        self.assertEqual(rpg_battle.club_skill(records), 255)
        strong = [300, 100, 100, 100, 300, 100, 100, 150, 0]
        with disc.DiscImage.open(REV4_CUE) as image:
            ctx = self.festival_context(image, choice=4)
            game = rpg_battle.Battle(ctx)
            self.assertEqual(game.player.hp, 1000)
            self.assertEqual(game.gang, [9999] * 3)
            while not game.player.flag & rpg_battle.MENU:
                game.tick(0)
            game.tick(festival.PAD_CIRCLE)
            self.assertEqual(game.player.flag, 1)
            lost = rpg_battle.play(self.festival_context(image, choice=4))
            self.assertEqual(lost["summary"]["outcome"], "lost")
            self.assertEqual(lost["stat_deltas"], {"stress": 5})
            for battle in range(1, 8):
                ctx = self.festival_context(image, choice=battle, stats=strong)
                before = ctx.girls[0]["field_1be"]
                played = rpg_battle.play(ctx)
                self.assertTrue(played["finished"])
                self.assertEqual(played["summary"]["outcome"], "won")
                gain = {4: 2, 5: 5, 7: 1}.get(battle, 0)
                self.assertEqual(played["girls"][0]["field_1be"], before + gain)
            ctx = self.festival_context(image, choice=6, stats=strong)
            ctx.event = 1
            self.assertEqual(rpg_battle.play(ctx)["summary"]["skill"], 1)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_every_festival_minigame_finishes_through_the_catalogue(self) -> None:
        girls = [{**girl, "eligible": index < 11} for index, girl in enumerate(taiiku.new_game_girls())]
        with disc.DiscImage.open(REV4_CUE) as image:
            for name in minigame.FESTIVAL_GAMES:
                played = minigame.load_minigame(image, {}, name, girls=girls)
                self.assertTrue(played["festival"]["finished"], name)
                self.assertTrue(host.played_out(played), name)

    @unittest.skipUnless(REV4_CUE.exists(), "local Rev 4 dump is not present")
    def test_taco_runs_three_bosses_and_ranks(self) -> None:
        def tap(game, button):
            game.tick(button)
            game.tick(0)

        def choose(game, row):
            while game.cursor != row:
                tap(game, festival.PAD_DOWN)
            tap(game, festival.PAD_CIRCLE)
            while game.mode == 3 and not game.finished:
                game.tick(0)

        with disc.DiscImage.open(REV4_CUE) as image:
            ctx = self.festival_context(image)
            game = taco.Taco(ctx)
            self.assertEqual(game.captions()[0][2], "GAME START")
            self.assertEqual(game.kind_nodes[11:], [9, 6, 6, 5, 13, 9])
            self.assertEqual(game.cos(0xA00), game.sin(0xE00))
            self.assertEqual(game.normalize(100, 0, 0)[0] >> 4, 256)
            choose(game, 1)
            self.assertEqual(game.mode, 4)
            tap(game, festival.PAD_RIGHT)
            self.assertEqual(game.options[0], 1)
            tap(game, festival.PAD_CROSS)
            choose(game, 3)
            self.assertEqual(game.mode, 7)
            tap(game, festival.PAD_CROSS)
            choose(game, 2)
            self.assertEqual(game.mode, 5)
            tap(game, festival.PAD_CIRCLE)
            choose(game, 0)
            self.assertEqual(game.mode, 11)
            for _ in range(120):
                game.tick(festival.PAD_CIRCLE)
            self.assertTrue(any(shot.on for shot in game.shots[0]))
            self.assertTrue(game.sprites())
            tap(game, taco.PAD_START)
            self.assertEqual(game.ending, "GAME OVER")
            while not game.finished:
                game.tick(game.autopilot())
            self.assertEqual(game.result()["summary"]["bosses"], 0)

            ctx = self.festival_context(image)
            game = taco.Taco(ctx)
            seen = set()
            while not game.finished and game.frame < 40000:
                game.tick(game.autopilot())
                if game.mode not in seen or game.frame % 300 == 0:
                    seen.add(game.mode)
                    game.captions()
                    game.sprites()
                    game.status()
            self.assertTrue(game.finished)
            self.assertLessEqual({11, 12, 21, 22, 31, 32, 45, 8, 9, 5}, seen)
            summary = game.result()["summary"]
            self.assertEqual(summary["ending"], "MISSION COMPLETE")
            self.assertEqual(summary["bosses"], 3)
            self.assertTrue(summary["ranking"].startswith(f"AAA {summary['score']}, "))
            self.assertEqual(ctx.lines[0]["text"], "GAME START")

            game = taco.Taco(self.festival_context(image))
            choose(game, 4)
            self.assertEqual(game.result()["summary"]["ending"], "exit")


if __name__ == "__main__":
    unittest.main()
