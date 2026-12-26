"""Rev 4 player stats and daily command effects from the dump.

Confirmed on the local Rev 4 dump: new-game halfwords are 体調 100,
文系/理系/芸術/運動 40, 雑学 32, 容姿 60, 根性 5, ストレス 0. Displayed
stats are the high half of a 32-bit value. Daily commands read 9-byte
rows from PSX.EXE at 0x800B67B0, and 部活 reads club rows at 0x800B67F8.
Positive gains use scale 1 on weekdays and 4 on holidays, then divide by
2 when the dump fail flag is set.
"""
from __future__ import annotations

import random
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
import exe

STAT_NAMES = (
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
STAT_LABELS_JA = (
    "体調",
    "文系",
    "理系",
    "芸術",
    "運動",
    "雑学",
    "容姿",
    "根性",
    "ストレス",
)
START_STATS = (100, 40, 40, 40, 40, 32, 60, 5, 0)
COMMAND_TABLE = 0x800B67B0
CLUB_TABLE = 0x800B67F8
EXE_PATH = "PSX.EXE"
DAY_COMMANDS = (
    "humanities",
    "science",
    "arts",
    "sports",
    "club",
    "play",
    "fashion",
    "rest",
)
STAT_MAX = 999
FIXED_SHIFT = 16


class StatsError(Exception):
    pass


def towards_zero_div(numer: int, denom: int) -> int:
    if denom == 0:
        raise StatsError("division by zero")
    quotient = abs(numer) // abs(denom)
    if (numer < 0) != (denom < 0):
        return -quotient
    return quotient


def start_stats() -> list[int]:
    return [value << FIXED_SHIFT for value in START_STATS]


def displayed(values: list[int]) -> list[int]:
    return [value >> FIXED_SHIFT for value in values]


def clamp_stat(value: int) -> int:
    if value < 0:
        return 0
    shown = value >> FIXED_SHIFT
    if shown > STAT_MAX:
        return STAT_MAX << FIXED_SHIFT
    return value


def signed_byte(value: int) -> int:
    return value - 256 if value >= 128 else value


def read_row(payload: bytes, t_addr: int, address: int) -> list[int]:
    offset = address - t_addr
    if offset < 0 or offset + 9 > len(payload):
        raise StatsError(f"stat row outside executable: {address:#x}")
    return [signed_byte(byte) for byte in payload[offset : offset + 9]]


def load_tables(image: disc.DiscImage) -> dict:
    loaded = exe.load_exe(EXE_PATH, image.read_file(EXE_PATH), None)
    commands = [
        read_row(loaded.payload, loaded.t_addr, COMMAND_TABLE + index * 9)
        for index in range(8)
    ]
    clubs = [
        read_row(loaded.payload, loaded.t_addr, CLUB_TABLE + index * 9)
        for index in range(11)
    ]
    return {
        "commands": commands,
        "clubs": clubs,
        "command_table": f"{COMMAND_TABLE:#010x}",
        "club_table": f"{CLUB_TABLE:#010x}",
    }


def success_roll(
    command_index: int,
    stats_shown: list[int],
    rng: random.Random,
    club_bonus: int = 0,
) -> int:
    """Return the dump fail flag: 1 halves later positive gains.

    Highly likely from PSX.EXE 0x8006BD38. The inner birthday biorhythm
    check is not Confirmed, so this roll uses the dump stat/16 term, the
    dump stress term, and a host RNG in place of BIOS rand.
    """
    if command_index == 7:
        base = 16
    elif command_index == 4:
        base = rng.randrange(17) + club_bonus
    elif command_index == 0:
        base = rng.randrange(17) + (stats_shown[1] >> 4)
    elif command_index == 1:
        base = rng.randrange(17) + (stats_shown[2] >> 4)
    elif command_index == 2:
        base = rng.randrange(17) + (stats_shown[3] >> 4)
    elif command_index == 3:
        base = rng.randrange(17) + (stats_shown[4] >> 4)
    elif command_index == 5:
        base = rng.randrange(17) + (stats_shown[5] >> 4)
    elif command_index == 6:
        base = rng.randrange(17) + (stats_shown[6] >> 4)
    else:
        raise StatsError(f"no success roll for command {command_index}")
    score = base + 6
    stress = stats_shown[8]
    stress_term = 4 if stress >= 97 else towards_zero_div(stress, 32)
    modulus = score + 4
    rolled = rng.randrange(max(modulus, 1))
    rolled = towards_zero_div(rolled * (8 - stress_term), 8)
    return 1 if rolled < 4 else 0


def command_row(tables: dict, command_index: int, club_index: int) -> list[int]:
    if command_index == 4:
        if club_index < 0 or club_index >= len(tables["clubs"]):
            raise StatsError(f"club index out of range: {club_index}")
        return list(tables["clubs"][club_index])
    if command_index < 0 or command_index >= len(tables["commands"]):
        raise StatsError(f"command index out of range: {command_index}")
    return list(tables["commands"][command_index])


def apply_command(
    values: list[int],
    tables: dict,
    command_index: int,
    holiday: bool,
    fail_flag: int,
    condition: int = 0,
    club_index: int = 0,
) -> list[int]:
    row = command_row(tables, command_index, club_index)
    scale = 4 if holiday else 1
    fail_div = 2 if fail_flag else 1
    sick_div = 2 if condition == 3 else 1
    weak_div = 1
    if condition in (1, 2) and command_index not in (5, 6, 7):
        weak_div = 2
    updated = list(values)
    for index, delta in enumerate(row):
        if delta > 0:
            amount = scale << 12
            amount = towards_zero_div(amount, fail_div)
            amount = towards_zero_div(amount, sick_div)
            amount = towards_zero_div(amount, weak_div)
            change = delta * amount
        else:
            change = delta << 12
        updated[index] = clamp_stat(updated[index] + change)
    return updated


def new_rng(seed: int | None = None) -> random.Random:
    return random.Random(seed)
