"""Daily hub loop for a Rev 4 dump.

Starts from the dump new-game calendar and stats, applies dump command
rows, and resolves hub prompts through the dictionary layer. Japanese
from the dump is the fallback. Day type 4 in `CALROM.NBN` starts sports
day on 95-06-03, 96-06-01, and 97-06-07.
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

import calendar as calendar_mod
import disc
import player
import save as save_mod
import stats as stats_mod
import strings
import taiiku

HUB_STRINGS = {
    "weekday_screen": ("PSX.EXE", 0x6F4E0),
    "weekday_prompt": ("PSX.EXE", 0x6F5F4),
    "holiday_screen": ("PSX.EXE", 0x70C60),
    "holiday_prompt": ("PSX.EXE", 0x70D48),
    "calendar": ("PSX.EXE", 0x6F63C),
    "condition": ("PSX.EXE", 0x729A0),
    "humanities": ("PSX.EXE", 0x729A8),
    "science": ("PSX.EXE", 0x729B0),
    "arts": ("PSX.EXE", 0x729B8),
    "sports": ("PSX.EXE", 0x729C0),
    "trivia": ("PSX.EXE", 0x729C8),
    "looks": ("PSX.EXE", 0x729D0),
    "guts": ("PSX.EXE", 0x729D8),
    "stress": ("PSX.EXE", 0x729E0),
}
COMMAND_ALIASES = {
    "humanities": 0,
    "bunkei": 0,
    "science": 1,
    "rikei": 1,
    "arts": 2,
    "sports": 3,
    "club": 4,
    "play": 5,
    "fashion": 6,
    "rest": 7,
}


class HubError(Exception):
    pass


def load_hub_string(
    image: disc.DiscImage,
    dictionary: dict[str, dict],
    key: str,
) -> dict:
    path, offset = HUB_STRINGS.get(key) or save_mod.SAVE_STRINGS[key]
    raw = strings.read_cstring(image.read_file(path), offset)
    resolved = strings.resolve_string(path, offset, raw, dictionary)
    resolved["key"] = key
    return resolved


def new_game(
    image: disc.DiscImage,
    dictionary: dict[str, dict] | None = None,
    profile: dict | None = None,
) -> dict:
    dictionary = dictionary or {}
    tables = stats_mod.load_tables(image)
    day_types = calendar_mod.load_day_types(image)
    date = calendar_mod.start_date()
    values = stats_mod.start_stats()
    girls = [{**girl, "field_1c6": 0} for girl in taiiku.new_game_girls()]
    if profile:
        name_tables = player.load_tables(image)
        values = player.start_stats(name_tables, profile)
        girls[player.SHIORI].update(player.shiori_start(name_tables, profile))
    holiday = calendar_mod.is_holiday(date["weekday"])
    prompt_key = "holiday_prompt" if holiday else "weekday_prompt"
    screen_key = "holiday_screen" if holiday else "weekday_screen"
    texts = {
        key: load_hub_string(image, dictionary, key)
        for key in (*HUB_STRINGS, *save_mod.SAVE_STRINGS)
    }
    return {
        "date": date,
        "day_types": day_types,
        "stats": values,
        "shown": stats_mod.displayed(values),
        "tables": tables,
        "club_index": 0,
        "condition": 0,
        "profile": profile,
        "girls": girls,
        "holiday": holiday,
        "prompt": texts[prompt_key],
        "screen": texts[screen_key],
        "texts": texts,
        "last_command": None,
        "last_fail": None,
    }


def parse_command(name: str) -> int:
    key = name.strip().lower()
    if key not in COMMAND_ALIASES:
        raise HubError(f"unknown hub command: {name}")
    return COMMAND_ALIASES[key]


def refresh_prompt(state: dict, image: disc.DiscImage, dictionary: dict[str, dict]) -> None:
    holiday = calendar_mod.is_holiday(state["date"]["weekday"])
    state["holiday"] = holiday
    prompt_key = "holiday_prompt" if holiday else "weekday_prompt"
    screen_key = "holiday_screen" if holiday else "weekday_screen"
    state["prompt"] = load_hub_string(image, dictionary, prompt_key)
    state["screen"] = load_hub_string(image, dictionary, screen_key)


def run_command(
    state: dict,
    image: disc.DiscImage,
    dictionary: dict[str, dict],
    command: str,
    rng,
) -> dict:
    if calendar_mod.is_sports_day(state["day_types"], state["date"]):
        raise HubError("sports day starts on this calendar day")
    index = parse_command(command)
    shown = stats_mod.displayed(state["stats"])
    fail_flag = stats_mod.success_roll(index, shown, rng)
    holiday = calendar_mod.is_holiday(state["date"]["weekday"])
    state["stats"] = stats_mod.apply_command(
        state["stats"],
        state["tables"],
        index,
        holiday,
        fail_flag,
        condition=state["condition"],
        club_index=state["club_index"],
    )
    state["shown"] = stats_mod.displayed(state["stats"])
    state["date"] = calendar_mod.advance(state["date"])
    state["last_command"] = stats_mod.DAY_COMMANDS[index]
    state["last_fail"] = bool(fail_flag)
    refresh_prompt(state, image, dictionary)
    return state


def public_state(state: dict) -> dict:
    date = state["date"]
    shown = state["shown"]
    return {
        "date": calendar_mod.format_date(date),
        "year": date["year"],
        "month": date["month"],
        "day": date["day"],
        "weekday": date["weekday"],
        "weekday_key": calendar_mod.weekday_key(date["weekday"]),
        "holiday": state["holiday"],
        "sports_day": calendar_mod.is_sports_day(state["day_types"], date),
        "elapsed": date["elapsed"],
        "stats": {
            name: shown[index] for index, name in enumerate(stats_mod.STAT_NAMES)
        },
        "prompt": state["prompt"],
        "screen": state["screen"],
        "stat_labels": {
            key: state["texts"][key]
            for key in (
                "condition",
                "humanities",
                "science",
                "arts",
                "sports",
                "trivia",
                "looks",
                "guts",
                "stress",
            )
        },
        "calendar_label": state["texts"]["calendar"],
        "profile": state["profile"],
        "save_labels": {key: state["texts"][key] for key in save_mod.SAVE_STRINGS},
        "last_command": state["last_command"],
        "last_fail": state["last_fail"],
        "club_index": state["club_index"],
        "club_index_note": "not_confirmed",
        "birthday_biorhythm": "not_confirmed",
        "command_table": state["tables"]["command_table"],
        "club_table": state["tables"]["club_table"],
    }
