"""Load Rev 4 conversation tables from a player dump.

Confirmed on the local Rev 4 dump: `EXEDIR/GEKO.EXN` writes the
`SERIFU/GEKO.BIN` outer table at `0x801996B8`. Each outer slot points at
an inner table of record pointers. Those pointers resolve to dialogue
units. The first Shiori encounter walks dump groups 12 and 13, then
branch groups 14 and 15 or group 16.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
RUNTIME = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

import disc
import serifu
import strings

GEKO_PATH = "/CDROM/SERIFU/GEKO.BIN"
OVERLAY_PATH = "/CDROM/EXEDIR/GEKO.EXN"
EXE_PATH = "PSX.EXE"
GEKO_BASE = 0x80197000
OUTER_RAM = 0x801996B8
OUTER_SLOT = 0x80144BA4
SPEAKER_OFFSET = 0x71850
OPENING_GROUPS = (12, 13)
BRANCH_GROUPS = {
    0: (14, 15),
    1: (16,),
}
MAX_INNER = 16


class EventError(Exception):
    pass


def u32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise EventError(f"word outside file: {offset:#x}")
    return struct.unpack_from("<I", data, offset)[0]


def in_geko(ram: int, size: int) -> bool:
    return GEKO_BASE <= ram < GEKO_BASE + size


def file_offset(ram: int) -> int:
    return ram - GEKO_BASE


def overlay_pointers(overlay: bytes) -> list[dict]:
    found: list[dict] = []
    offset = 0
    limit = min(len(overlay), 0x400)
    while offset + 16 <= limit:
        words = struct.unpack_from("<IIII", overlay, offset)
        ops = tuple(word >> 26 for word in words)
        if ops == (0x0F, 0x0D, 0x0F, 0x2B):
            pointer = ((words[0] & 0xFFFF) << 16) | (words[1] & 0xFFFF)
            dest = (((words[2] & 0xFFFF) << 16) + (words[3] & 0xFFFF)) & 0xFFFFFFFF
            found.append(
                {
                    "overlay_offset": offset,
                    "pointer": pointer,
                    "dest": dest,
                }
            )
            offset += 16
            continue
        offset += 4
    return found


def covering_unit(units: list[serifu.Unit], start: int) -> serifu.Unit:
    matches = [
        unit
        for unit in units
        if unit.source_file == "SERIFU/GEKO.BIN" and unit.start <= start < unit.end
    ]
    if not matches:
        raise EventError(f"no GEKO unit covers {start:#x}")
    if len(matches) > 1:
        raise EventError(f"GEKO unit cover is not unique: {start:#x}")
    return matches[0]


def walk_group(
    geko: bytes,
    units: list[serifu.Unit],
    outer_offset: int,
    group: int,
) -> list[str]:
    inner_ram = u32(geko, outer_offset + group * 4)
    if not in_geko(inner_ram, len(geko)):
        raise EventError(f"group {group} inner table is outside GEKO.BIN")
    inner_offset = file_offset(inner_ram)
    ids: list[str] = []
    for index in range(MAX_INNER):
        pointer = u32(geko, inner_offset + index * 4)
        if not in_geko(pointer, len(geko)):
            break
        try:
            unit = covering_unit(units, file_offset(pointer))
        except EventError:
            break
        if unit.id not in ids:
            ids.append(unit.id)
    if not ids:
        raise EventError(f"group {group} has no dialogue records")
    return ids


def load_speaker(image: disc.DiscImage, dictionary: dict[str, dict]) -> dict:
    raw = strings.read_cstring(image.read_file(EXE_PATH), SPEAKER_OFFSET)
    resolved = strings.resolve_string(EXE_PATH, SPEAKER_OFFSET, raw, dictionary)
    resolved["key"] = "speaker"
    return resolved


def load_geko_first(
    image: disc.DiscImage,
    dictionary: dict[str, dict] | None = None,
) -> dict:
    dictionary = dictionary or {}
    overlay = image.read_file(OVERLAY_PATH)
    geko = image.read_file(GEKO_PATH)
    pointers = overlay_pointers(overlay)
    outer = next((item for item in pointers if item["dest"] == OUTER_SLOT), None)
    if outer is None or outer["pointer"] != OUTER_RAM:
        raise EventError("GEKO.EXN does not write the outer dialogue table")
    outer_offset = file_offset(OUTER_RAM)
    if u32(geko, outer_offset + 12 * 4) != GEKO_BASE + 0x1C7C:
        raise EventError("GEKO outer group 12 does not match the dump table")
    units = [
        unit
        for unit in serifu.load_units(image)
        if unit.source_file == "SERIFU/GEKO.BIN"
    ]
    opening: list[str] = []
    for group in OPENING_GROUPS:
        opening.extend(walk_group(geko, units, outer_offset, group))
    branches = {
        str(choice): [
            unit_id
            for group in groups
            for unit_id in walk_group(geko, units, outer_offset, group)
        ]
        for choice, groups in BRANCH_GROUPS.items()
    }
    speaker = load_speaker(image, dictionary)
    event_files = [
        entry.path
        for entry in disc.flatten(image.root)
        if entry.path.startswith("/CDROM/EVENT/") and entry.path.endswith(".BIN")
    ]
    return {
        "id": "shiori-first",
        "title": "Shiori first encounter",
        "speaker": speaker["text"],
        "speaker_entry": speaker,
        "source_file": "SERIFU/GEKO.BIN",
        "overlay": "EXEDIR/GEKO.EXN",
        "outer_table": f"{OUTER_RAM:#010x}",
        "opening_groups": list(OPENING_GROUPS),
        "branch_groups": {str(key): list(value) for key, value in BRANCH_GROUPS.items()},
        "opening": opening,
        "choice_unit": opening[-1],
        "branches": branches,
        "event_files": len(event_files),
        "event_bytecode": "not_confirmed",
        "group_order": "highly_likely",
    }
