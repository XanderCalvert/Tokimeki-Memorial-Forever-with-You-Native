"""Play a mapped scene by looking up each unit ID at runtime."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
RUNTIME = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

import disc
import event
import layout
import script
import serifu

SCENES = ROOT / "data" / "scenes"
DEFAULT_SCENE = SCENES / "shiori-first.json"
BOX_WIDTH = 42
BOX_HEIGHT = 4


class SceneError(Exception):
    pass


def load_scene_def(path: Path | None = None) -> dict:
    scene_path = DEFAULT_SCENE if path is None else Path(path)
    with scene_path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict) or "opening" not in payload:
        raise SceneError(f"bad scene file: {scene_path}")
    return payload


def scene_unit_ids(scene: dict, choice: int | None = None) -> list[str]:
    ids = list(scene["opening"])
    if choice is None:
        return ids
    branches = scene.get("branches") or {}
    key = str(choice)
    if key not in branches:
        raise SceneError(f"unknown choice: {choice}")
    ids.extend(branches[key])
    return ids


def resolve_scene_units(
    image: disc.DiscImage,
    dictionary: dict[str, dict],
    unit_ids: list[str],
    given_name: str,
) -> list[dict]:
    units = serifu.load_units(image)
    resolved = []
    for unit_id in unit_ids:
        unit = serifu.find_unit(units, unit_id)
        following = serifu.next_unit(units, unit)
        resolved.append(
            script.resolve_player_unit(unit, dictionary, following, given_name)
        )
    return resolved


def layout_unit(unit: dict, width: int = BOX_WIDTH, height: int = BOX_HEIGHT) -> dict:
    if unit.get("choices"):
        wrapped = []
        for index, option in enumerate(unit["choices"]):
            wrapped.extend(layout.wrap_line(f"{index}: {option}", width))
        return {
            **unit,
            "pages": layout.paginate(wrapped, height),
            "wrapped": wrapped,
        }
    pages = layout.layout_lines(unit["lines"], width, height)
    wrapped = layout.wrap_lines(unit["lines"], width)
    return {**unit, "pages": pages, "wrapped": wrapped}


def play_scene(
    image: disc.DiscImage,
    dictionary: dict[str, dict],
    scene: dict,
    given_name: str,
    choice: int | None = None,
    width: int = BOX_WIDTH,
    height: int = BOX_HEIGHT,
) -> dict:
    opening_ids = scene_unit_ids(scene, None)
    opening = [
        layout_unit(unit, width, height)
        for unit in resolve_scene_units(image, dictionary, opening_ids, given_name)
    ]
    branch = []
    if choice is not None:
        branch_ids = scene["branches"][str(choice)]
        branch = [
            layout_unit(unit, width, height)
            for unit in resolve_scene_units(
                image, dictionary, branch_ids, given_name
            )
        ]
    return {
        "id": scene["id"],
        "title": scene.get("title", scene["id"]),
        "speaker": scene["speaker"],
        "choice": choice,
        "opening": opening,
        "branch": branch,
        "units": opening + branch,
        "source": scene.get("source_file"),
        "overlay": scene.get("overlay"),
        "event_bytecode": scene.get("event_bytecode"),
        "group_order": scene.get("group_order"),
        "speaker_language": (scene.get("speaker_entry") or {}).get("language"),
    }


def load_dump_scene(
    image: disc.DiscImage,
    dictionary: dict[str, dict],
) -> dict:
    return event.load_geko_first(image, dictionary)
