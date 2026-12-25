"""Boot a player-supplied Rev 4 dump on PC.

Reads SYSTEM.CNF, loads the named executable through native disc I/O, and
reaches the title screen and the name-entry / opening path. Original
MIPS is not executed yet. Movies stay on the dump for a later phase.
"""
from __future__ import annotations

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
import exe
import layout
import strings

# Confirmed on the local Rev 4 dump.
BOOT_STRINGS = {
    "memory_card": ("PSX.EXE", 0x750C8),
    "surname_prompt": ("CDROM/EXEDIR/NAME_ENT.EXN", 0x1AD14),
    "given_prompt": ("CDROM/EXEDIR/NAME_ENT.EXN", 0x1AD34),
    "nickname_prompt": ("CDROM/EXEDIR/NAME_ENT.EXN", 0x1AD40),
    "intro_name": ("CDROM/EXEDIR/NAME_ENT.EXN", 0x1B200),
    "intro_pass": ("CDROM/EXEDIR/NAME_ENT.EXN", 0x1B234),
}
OPENING_FILES = ("KONAMIC3.STR", "OPENXA.STR")
TITLE_ACTIONS = ("Game start", "Options")
BOX_WIDTH = 42
BOX_HEIGHT = 4


class BootError(Exception):
    pass


def parse_system_cnf(data: bytes) -> dict:
    text = data.decode("ascii")
    values = {}
    for raw_line in text.splitlines():
        if "=" not in raw_line:
            continue
        key, value = raw_line.split("=", 1)
        values[key.strip().upper()] = value.strip()
    boot = values.get("BOOT", "")
    if not boot.lower().startswith("cdrom:"):
        raise BootError("SYSTEM.CNF has no cdrom boot file")
    name = boot.split(":", 1)[1]
    name = name.split(";", 1)[0]
    stack = values.get("STACK")
    return {
        "boot": name,
        "tcb": values.get("TCB"),
        "event": values.get("EVENT"),
        "stack": int(stack, 16) if stack else None,
        "raw": values,
    }


def disc_path_for(boot_name: str) -> str:
    return boot_name.replace("\\", "/").lstrip("/")


def player_names(surname: str, given_name: str) -> tuple[str, str]:
    surname = surname.strip()
    given_name = given_name.strip()
    ja_name = f"{surname}{given_name}"
    en_name = " ".join(part for part in (surname, given_name) if part)
    return ja_name, en_name


def load_boot_string(
    image: disc.DiscImage,
    dictionary: dict[str, dict],
    key: str,
    ja_name: str = "",
    en_name: str = "",
) -> dict:
    path, offset = BOOT_STRINGS[key]
    data = image.read_file(path)
    raw = strings.read_cstring(data, offset)
    resolved = strings.resolve_string(
        path, offset, raw, dictionary, ja_name, en_name
    )
    resolved["key"] = key
    resolved["pages"] = layout.layout_lines(resolved["lines"], BOX_WIDTH, BOX_HEIGHT)
    return resolved


def boot_dump(
    image: disc.DiscImage,
    dictionary: dict[str, dict] | None = None,
    started: bool = False,
    surname: str = "",
    given_name: str = "",
    nickname: str = "",
) -> dict:
    dictionary = dictionary or {}
    cnf_entry = image.find("SYSTEM.CNF")
    cnf = parse_system_cnf(image.read_file("SYSTEM.CNF"))
    exe_path = disc_path_for(cnf["boot"])
    exe_entry = image.find(exe_path)
    loaded = exe.load_exe(exe_path, image.read_file(exe_path), cnf["stack"])
    mapped = exe.read_ram(loaded, loaded.t_addr, min(16, loaded.t_size))
    if mapped != loaded.payload[: len(mapped)]:
        raise BootError("executable payload is not mapped at t_addr")
    opening = []
    for path in OPENING_FILES:
        try:
            entry = image.find(path)
        except disc.DiscError as exc:
            raise BootError(f"opening file missing: {path}") from exc
        opening.append({"path": path, "lba": entry.extent, "size": entry.size})
    overlay = image.find("CDROM/EXEDIR/NAME_ENT.EXN")
    options = image.find("CDROM/EXEDIR/OPTION.EXN")
    ja_name, en_name = player_names(surname, given_name)
    memory_card = load_boot_string(image, dictionary, "memory_card")
    screen = "title"
    prompts = []
    intro = []
    if started:
        screen = "name_entry"
        prompts = [
            load_boot_string(image, dictionary, "surname_prompt"),
            load_boot_string(image, dictionary, "given_prompt"),
            load_boot_string(image, dictionary, "nickname_prompt"),
        ]
        if surname.strip() and given_name.strip():
            screen = "opening"
            intro = [
                load_boot_string(
                    image, dictionary, "intro_name", ja_name, en_name
                ),
                load_boot_string(
                    image, dictionary, "intro_pass", ja_name, en_name
                ),
            ]
    return {
        "cnf": {
            "lba": cnf_entry.extent,
            "size": cnf_entry.size,
            "boot": cnf["boot"],
            "tcb": cnf["tcb"],
            "event": cnf["event"],
            "stack": None if cnf["stack"] is None else f"0x{cnf['stack']:08x}",
        },
        "exe": {
            "path": exe_path,
            "lba": exe_entry.extent,
            "size": exe_entry.size,
            "pc0": f"0x{loaded.pc0:08x}",
            "gp0": f"0x{loaded.gp0:08x}",
            "t_addr": f"0x{loaded.t_addr:08x}",
            "t_size": loaded.t_size,
            "stack": f"0x{loaded.s_addr:08x}",
            "mapped": True,
        },
        "overlay": {
            "path": "CDROM/EXEDIR/NAME_ENT.EXN",
            "lba": overlay.extent,
            "size": overlay.size,
        },
        "options_overlay": {
            "path": "CDROM/EXEDIR/OPTION.EXN",
            "lba": options.extent,
            "size": options.size,
        },
        "opening_files": opening,
        "memory_card": memory_card,
        "screen": screen,
        "title_actions": list(TITLE_ACTIONS),
        "prompts": prompts,
        "intro": intro,
        "surname": surname,
        "given_name": given_name,
        "nickname": nickname,
        "full_name": en_name,
        "ja_name": ja_name,
    }
