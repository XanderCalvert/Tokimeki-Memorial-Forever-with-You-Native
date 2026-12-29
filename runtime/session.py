"""Load a player-supplied dump and dictionary for the native host.

Identifies the dump before reading game data. Unknown dumps are refused.
The dump is not written.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
RUNTIME = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

import boot
import calendar as calendar_mod
import check_disc
import disc
import event
import gfx
import hub as hub_mod
import minigame as minigame_mod
import player
import save as save_mod
import taiiku as taiiku_mod
import scene
import serifu
import sound
import stats as stats_mod

DEFAULT_DICT = ROOT / "translations" / "en-GB"
PROOF_UNIT_ID = "f15b7969b38797d9"
DEFAULT_GIVEN_NAME = "Player"
DEFAULT_SURNAME = "Player"


class HostError(Exception):
    pass


def dump_hashes(target: Path) -> list[str]:
    _cue, tracks = check_disc.resolve_tracks(target)
    return [check_disc.sha1_file(path) for path in tracks]


def identify_dump(target: Path) -> dict:
    db = check_disc.load_db(check_disc.DEFAULT_DB)
    _cue, tracks = check_disc.resolve_tracks(target)
    hashed = check_disc.hash_tracks(tracks)
    matched = check_disc.match_disc(db, hashed)
    if matched is None:
        raise HostError(f"unknown dump: {target}")
    shared = db.get("shared_track2")
    if shared and len(hashed) > 1:
        track2_ok = (
            hashed[1]["sha1"] == shared["sha1"] and hashed[1]["size"] == shared["size"]
        )
        if not track2_ok:
            raise HostError(f"unexpected Track 2 for {matched['id']}")
    return matched


def load_proof(
    dump_path: Path,
    dict_path: Path | None = None,
    unit_id: str = PROOF_UNIT_ID,
) -> dict:
    dump_path = Path(dump_path)
    dict_path = DEFAULT_DICT if dict_path is None else Path(dict_path)
    before = dump_hashes(dump_path)
    matched = identify_dump(dump_path)
    with disc.DiscImage.open(dump_path) as image:
        units = serifu.load_units(image)
        unit = serifu.find_unit(units, unit_id)
        following = serifu.next_unit(units, unit)
    resolved = serifu.resolve_unit(
        unit, serifu.load_dictionary(dict_path), following
    )
    after = dump_hashes(dump_path)
    if before != after:
        raise HostError("dump changed while loading")
    return {
        "dump": str(dump_path),
        "dict": str(dict_path),
        "match": matched["id"],
        "title": matched["title"],
        "unit": resolved,
        "dump_unchanged": True,
    }


def load_scene(
    dump_path: Path,
    dict_path: Path | None = None,
    scene_path: Path | None = None,
    given_name: str = DEFAULT_GIVEN_NAME,
    choice: int | None = None,
) -> dict:
    dump_path = Path(dump_path)
    dict_path = DEFAULT_DICT if dict_path is None else Path(dict_path)
    before = dump_hashes(dump_path)
    matched = identify_dump(dump_path)
    dictionary = serifu.load_dictionary(dict_path)
    with disc.DiscImage.open(dump_path) as image:
        if scene_path is None:
            scene_def = event.load_geko_first(image, dictionary)
        else:
            scene_def = scene.load_scene_def(scene_path)
        played = scene.play_scene(
            image, dictionary, scene_def, given_name, choice
        )
        graphics = gfx.load_dialogue(image)
        audio = sound.load_scene_audio(image, dump_path)
    after = dump_hashes(dump_path)
    if before != after:
        raise HostError("dump changed while loading")
    return {
        "dump": str(dump_path),
        "dict": str(dict_path),
        "match": matched["id"],
        "title": matched["title"],
        "given_name": given_name,
        "scene": played,
        "graphics": graphics,
        "audio": audio,
        "dump_unchanged": True,
    }


def load_hub(
    dump_path: Path,
    dict_path: Path | None = None,
    seed: int | None = None,
    names: dict | None = None,
    load_slot: int | None = None,
    save_dir: Path = save_mod.DEFAULT_SAVE_DIR,
) -> dict:
    """Open the hub on a new game, a named new game, or a saved slot."""
    dump_path = Path(dump_path)
    dict_path = DEFAULT_DICT if dict_path is None else Path(dict_path)
    before = dump_hashes(dump_path)
    matched = identify_dump(dump_path)
    dictionary = serifu.load_dictionary(dict_path)
    with disc.DiscImage.open(dump_path) as image:
        assets = gfx.load_assets(image)
        rng = stats_mod.new_rng(seed)
        profile = None
        if names is not None and load_slot is None:
            profile = player.make_profile(player.load_tables(image), rng, **names)
        game = hub_mod.new_game(image, dictionary, profile)
        if load_slot is not None:
            save_mod.restore(game, save_mod.read_save(save_dir, load_slot, matched["id"]))
            hub_mod.refresh_prompt(game, image, dictionary)
        graphics = gfx.hub_graphics(assets, game)
    after = dump_hashes(dump_path)
    if before != after:
        raise HostError("dump changed while loading")
    return {
        "dump": str(dump_path),
        "dict": str(dict_path),
        "match": matched["id"],
        "title": matched["title"],
        "graphics": graphics,
        "hub": hub_mod.public_state(game),
        "game": game,
        "assets": assets,
        "dictionary": dictionary,
        "rng": rng,
        "save_dir": Path(save_dir),
        "loaded_slot": load_slot,
        "dump_unchanged": True,
    }


def save_hub(session: dict, slot: int) -> Path:
    path = save_mod.write_save(
        session["save_dir"], slot, session["game"], session["match"], Path(session["dump"])
    )
    session["saved_slot"] = slot
    return path


def load_hub_slot(session: dict, slot: int) -> dict:
    """Swap a saved slot into an open hub session."""
    payload = save_mod.read_save(session["save_dir"], slot, session["match"])
    save_mod.restore(session["game"], payload)
    with disc.DiscImage.open(Path(session["dump"])) as image:
        hub_mod.refresh_prompt(session["game"], image, session["dictionary"])
    session["graphics"] = gfx.hub_graphics(session["assets"], session["game"])
    session["hub"] = hub_mod.public_state(session["game"])
    session["loaded_slot"] = slot
    return session


def apply_hub_commands(session: dict, commands: list[str]) -> dict:
    dump_path = Path(session["dump"])
    before = dump_hashes(dump_path)
    with disc.DiscImage.open(dump_path) as image:
        for command in commands:
            hub_mod.run_command(
                session["game"],
                image,
                session["dictionary"],
                command,
                session["rng"],
            )
            if hub_mod.public_state(session["game"])["sports_day"]:
                break
        session["graphics"] = gfx.hub_graphics(session["assets"], session["game"])
        session["hub"] = hub_mod.public_state(session["game"])
    after = dump_hashes(dump_path)
    if before != after:
        raise HostError("dump changed while loading")
    session["dump_unchanged"] = True
    return session


def load_audio(
    dump_path: Path,
    kind: str,
    name: str | None = None,
) -> dict:
    dump_path = Path(dump_path)
    before = dump_hashes(dump_path)
    matched = identify_dump(dump_path)
    with disc.DiscImage.open(dump_path) as image:
        audio = sound.load_named(image, dump_path, kind, name)
    after = dump_hashes(dump_path)
    if before != after:
        raise HostError("dump changed while loading")
    return {
        "dump": str(dump_path),
        "match": matched["id"],
        "title": matched["title"],
        "audio": audio,
        "dump_unchanged": True,
    }


def load_minigame(
    dump_path: Path,
    dict_path: Path | None = None,
    name: str | None = None,
    choice: int | None = None,
    club: str = "baseball",
    mash_every: int = 8,
    sports: int | None = None,
    run_race: bool = True,
    event: int | None = None,
    partner: int = 0,
    load_slot: int | None = None,
    save_dir: Path = save_mod.DEFAULT_SAVE_DIR,
    girls: list[dict] | None = None,
    condition: int | None = None,
    seed: int | None = None,
    eligible: list[int] | None = None,
    names: dict | None = None,
    driver=None,
) -> dict:
    """Open a minigame on new-game values, or on a saved slot's stats and girls."""
    dump_path = Path(dump_path)
    dict_path = DEFAULT_DICT if dict_path is None else Path(dict_path)
    before = dump_hashes(dump_path)
    matched = identify_dump(dump_path)
    dictionary = serifu.load_dictionary(dict_path)
    saved = None if load_slot is None else save_mod.read_save(save_dir, load_slot, matched["id"])
    if sports is None:
        sports = taiiku_mod.NEW_GAME_SPORTS
        if saved:
            sports = stats_mod.displayed(saved["stats"])[stats_mod.STAT_NAMES.index("sports")]
    if girls is None:
        girls = saved["girls"] if saved else taiiku_mod.new_game_girls()
    if eligible is not None:
        if any(girl < 0 or girl >= len(girls) for girl in eligible):
            raise HostError("--girls takes girl numbers from 0 to 15")
        girls = [{**girl, "eligible": index in eligible} for index, girl in enumerate(girls)]
    if condition is None:
        condition = saved["condition"] if saved else 0
    shown = stats_mod.displayed(saved["stats"]) if saved else list(stats_mod.START_STATS)
    guts = shown[stats_mod.STAT_NAMES.index("guts")]
    stress = shown[stats_mod.STAT_NAMES.index("stress")]
    seed = 1 if seed is None else seed
    with disc.DiscImage.open(dump_path) as image:
        profile = saved["profile"] if saved else None
        if names and not saved and name in minigame_mod.FESTIVAL_GAMES:
            profile = player.make_profile(player.load_tables(image), stats_mod.new_rng(seed), **names)
        played = minigame_mod.load_minigame(
            image,
            dictionary,
            name,
            choice,
            club,
            mash_every=mash_every,
            sports=sports,
            run_race=run_race,
            event=event,
            condition=condition,
            girls=girls,
            partner=partner,
            guts=guts,
            stress=stress,
            seed=seed,
            stats=shown,
            profile=profile,
            club_index=saved["club_index"] if saved else 0,
            driver=driver,
        )
    festival = played.get("festival")
    if saved and festival and festival["finished"]:
        keep_festival(saved, festival)
    match = played.get("match")
    if saved and match:
        saved["stats"][stats_mod.STAT_NAMES.index("guts")] += match["guts_delta"] << stats_mod.FIXED_SHIFT
        saved["stats"][stats_mod.STAT_NAMES.index("stress")] += (
            match["stress_delta"] << stats_mod.FIXED_SHIFT
        )
        saved["girls"] = match["girls"]
    after = dump_hashes(dump_path)
    if before != after:
        raise HostError("dump changed while loading")
    return {
        "dump": str(dump_path),
        "dict": str(dict_path),
        "match": matched["id"],
        "title": matched["title"],
        "minigame": played,
        "sports": sports,
        "condition": condition,
        "girls": girls,
        "partner": partner,
        "seed": seed,
        "names": names,
        "saved": saved,
        "loaded_slot": load_slot,
        "save_dir": Path(save_dir),
        "dump_unchanged": True,
    }


def keep_festival(saved: dict, festival: dict) -> None:
    """Carry a finished festival minigame's girl and stat changes into a save."""
    saved["girls"] = [dict(girl) for girl in festival["girls"]]
    for stat, delta in festival["stat_deltas"].items():
        index = stats_mod.STAT_NAMES.index(stat)
        saved["stats"][index] = stats_mod.clamp_stat(
            saved["stats"][index] + (delta << stats_mod.FIXED_SHIFT)
        )


def start_hub_sports_day(
    session: dict,
    choice: int | None = None,
    event: int | None = None,
    partner: int = 0,
    mash_every: int = 8,
    run_race: bool = False,
) -> dict:
    """Open sports day from the hub date, using that hub's sports, condition, and girls."""
    if not session["hub"]["sports_day"]:
        raise HostError("sports day starts on its calendar day")
    game = session["game"]
    sports = stats_mod.displayed(game["stats"])[stats_mod.STAT_NAMES.index("sports")]
    played = load_minigame(
        Path(session["dump"]),
        Path(session["dict"]),
        "sports-day",
        choice,
        mash_every=mash_every,
        sports=sports,
        run_race=run_race,
        event=event,
        partner=partner,
        girls=game["girls"],
        condition=game["condition"],
    )
    played["from_hub"] = True
    played["hub_date"] = session["hub"]["date"]
    return played


def finish_hub_sports_day(session: dict, girls: list[dict] | None = None) -> dict:
    """Keep sports-day girl results and move the hub to the next day."""
    if girls is not None:
        session["game"]["girls"] = girls
    dump_path = Path(session["dump"])
    before = dump_hashes(dump_path)
    with disc.DiscImage.open(dump_path) as image:
        session["game"]["date"] = calendar_mod.advance(session["game"]["date"])
        hub_mod.refresh_prompt(session["game"], image, session["dictionary"])
        session["graphics"] = gfx.hub_graphics(session["assets"], session["game"])
        session["hub"] = hub_mod.public_state(session["game"])
    after = dump_hashes(dump_path)
    if before != after:
        raise HostError("dump changed while loading")
    session["dump_unchanged"] = True
    return session


def save_minigame(session: dict, slot: int) -> Path:
    """Write the loaded save back with the girl values the event changed."""
    if not session.get("saved"):
        raise HostError("load a save before saving a minigame result")
    path = save_mod.write_save(
        session["save_dir"], slot, session["saved"], session["match"], Path(session["dump"])
    )
    session["saved_slot"] = slot
    return path


def load_boot(
    dump_path: Path,
    dict_path: Path | None = None,
    started: bool = False,
    surname: str = "",
    given_name: str = "",
    nickname: str = "",
) -> dict:
    dump_path = Path(dump_path)
    dict_path = DEFAULT_DICT if dict_path is None else Path(dict_path)
    before = dump_hashes(dump_path)
    matched = identify_dump(dump_path)
    dictionary = serifu.load_dictionary(dict_path)
    with disc.DiscImage.open(dump_path) as image:
        booted = boot.boot_dump(
            image,
            dictionary,
            started=started,
            surname=surname,
            given_name=given_name,
            nickname=nickname,
        )
        audio = sound.load_boot_audio(image, dump_path)
    after = dump_hashes(dump_path)
    if before != after:
        raise HostError("dump changed while loading")
    return {
        "dump": str(dump_path),
        "dict": str(dict_path),
        "match": matched["id"],
        "title": matched["title"],
        "boot": booted,
        "audio": audio,
        "dump_unchanged": True,
    }
