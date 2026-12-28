"""PC saves for the native host, kept outside the player's dump.

Confirmed on the local Rev 4 dump: the original keeps 15 numbered saves
plus one system file. A PC save is a JSON file per slot. It holds the
state the native runtime tracks today: date, stats, club, names, and girl
fields. Original memory-card images are left aside; their layout is in
docs/SAVES.md.
"""
from __future__ import annotations

import json
import os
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
import player
import stats as stats_mod

SCHEMA_VERSION = 1
SLOT_COUNT = 15
DEFAULT_SAVE_DIR = ROOT / "saves"
GIRL_COUNT = 16
GIRL_FIELDS = ("field_1c2", "field_1be", "field_1c6")
SAVE_STRINGS = {
    "save": ("PSX.EXE", 0x6F6CC),
    "load": ("PSX.EXE", 0x6F6D4),
    "save_prompt": ("PSX.EXE", 0x6F7CC),
    "load_prompt": ("PSX.EXE", 0x6F864),
    "continue_prompt": ("PSX.EXE", 0x6F8B4),
    "broken": ("PSX.EXE", 0x6F660),
}


class SaveError(Exception):
    pass


def slot_path(save_dir: Path, slot: int) -> Path:
    if not 1 <= slot <= SLOT_COUNT:
        raise SaveError(f"save slot must be 1 to {SLOT_COUNT}: {slot}")
    return Path(save_dir) / f"slot{slot:02d}.json"


def is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_payload(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise SaveError("save is not a JSON object")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise SaveError(f"unsupported save version: {payload.get('schema_version')}")
    date = payload.get("date")
    keys = ("year", "month", "day", "weekday", "elapsed")
    if not isinstance(date, dict) or not all(is_int(date.get(key)) for key in keys):
        raise SaveError("save has no valid date")
    if not 1 <= date["month"] <= 12 or not 0 <= date["weekday"] <= 6 or date["elapsed"] < 0:
        raise SaveError("save date is out of range")
    if not 1 <= date["day"] <= calendar_mod.month_length(date["year"], date["month"]):
        raise SaveError("save date is out of range")
    values = payload.get("stats")
    top = (stats_mod.STAT_MAX + 1) << stats_mod.FIXED_SHIFT
    if (
        not isinstance(values, list)
        or len(values) != len(stats_mod.STAT_NAMES)
        or not all(is_int(value) and 0 <= value < top for value in values)
    ):
        raise SaveError("save has no valid stats")
    if not is_int(payload.get("club_index")) or not 0 <= payload["club_index"] <= 10:
        raise SaveError("save has no valid club")
    if not is_int(payload.get("condition")) or not 0 <= payload["condition"] <= 3:
        raise SaveError("save has no valid condition")
    girls = payload.get("girls")
    if (
        not isinstance(girls, list)
        or len(girls) != GIRL_COUNT
        or not all(
            isinstance(girl, dict) and all(is_int(girl.get(key)) for key in GIRL_FIELDS)
            for girl in girls
        )
    ):
        raise SaveError("save has no valid girl fields")
    if not isinstance(payload.get("profile"), dict):
        raise SaveError("save has no player profile")
    try:
        player.check_profile(payload["profile"])
    except player.PlayerError as exc:
        raise SaveError(str(exc)) from exc
    return payload


def build_payload(game: dict, disc_id: str) -> dict:
    if not game.get("profile"):
        raise SaveError("name the player before saving")
    return check_payload(
        {
            "schema_version": SCHEMA_VERSION,
            "disc": disc_id,
            "date": dict(game["date"]),
            "stats": list(game["stats"]),
            "club_index": game["club_index"],
            "condition": game["condition"],
            "profile": dict(game["profile"]),
            "girls": [dict(girl) for girl in game["girls"]],
        }
    )


def write_save(save_dir: Path, slot: int, game: dict, disc_id: str, dump_path: Path) -> Path:
    path = slot_path(save_dir, slot)
    dump_dir = Path(dump_path).resolve().parent
    target = path.resolve()
    if dump_dir in target.parents:
        raise SaveError(f"saves stay outside the dump folder: {dump_dir}")
    text = json.dumps(build_payload(game, disc_id), ensure_ascii=False, indent=2) + "\n"
    target.parent.mkdir(parents=True, exist_ok=True)
    # Replace in one step so a crash keeps the previous save.
    partial = target.with_suffix(".tmp")
    partial.write_text(text, encoding="utf-8")
    os.replace(partial, target)
    return target


def read_save(save_dir: Path, slot: int, disc_id: str) -> dict:
    path = slot_path(save_dir, slot)
    if not path.is_file():
        raise SaveError(f"save slot {slot} is empty")
    try:
        payload = check_payload(json.loads(path.read_text(encoding="utf-8")))
    except ValueError as exc:
        raise SaveError(f"save slot {slot} is broken") from exc
    except SaveError as exc:
        raise SaveError(f"save slot {slot} is broken: {exc}") from exc
    if payload.get("disc") != disc_id:
        raise SaveError(f"save slot {slot} belongs to {payload.get('disc')}, not {disc_id}")
    return payload


def list_saves(save_dir: Path, disc_id: str) -> list[dict]:
    """One row per used slot, with the date and names the original list shows."""
    rows = []
    for slot in range(1, SLOT_COUNT + 1):
        if not slot_path(save_dir, slot).is_file():
            continue
        try:
            payload = read_save(save_dir, slot, disc_id)
        except SaveError as exc:
            rows.append({"slot": slot, "error": str(exc)})
            continue
        profile = payload["profile"]
        rows.append(
            {
                "slot": slot,
                "date": calendar_mod.format_date(payload["date"]),
                "name": f"{profile['surname']} {profile['given_name']}",
                "nickname": profile["nickname"],
            }
        )
    return rows


def restore(game: dict, payload: dict) -> None:
    for key in ("date", "stats", "club_index", "condition", "profile", "girls"):
        game[key] = payload[key]
    game["shown"] = stats_mod.displayed(game["stats"])
    game["last_command"] = None
    game["last_fail"] = None
