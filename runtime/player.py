"""Name-entry results for a Rev 4 dump: names, birthdays, blood types.

Confirmed on the local Rev 4 dump: `NAME_ENT.EXN` asks for the surname,
given name, and nickname, then the player's birthday and blood type, then
Shiori's. The confirm step at `0x80138C1C` drops blank cells and stores
the surname at `0x800E6224`, given name at `0x800E622C`, nickname at
`0x800E6234`, and full name at `0x800E6214`. Blood type is stored as
A=1, B=2, AB=3, O=0. An empty name takes one of 15 dump defaults. An
unset birthday or blood type is rolled; the roll never picks O.
`0x80138F60` then sets Shiori's starting fields from both blood types.

The original grid holds 3, 3, and 5 full-width characters. PC names may
be longer. Host RNG stands in for BIOS `rand`.
"""
from __future__ import annotations

import random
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
import stats as stats_mod
import strings

OVERLAY_PATH = "CDROM/EXEDIR/NAME_ENT.EXN"
OVERLAY_BASE = 0x80132000
CONFIRM_ADDR = 0x80138C2C
CONFIRM_WORD = 0x24636158  # addiu v1,v1,0x6158
DEFAULT_COUNT = 15
DEFAULT_POOLS = {
    "surname": (0x8014CE9C, 8),
    "given_name": (0x8014CF14, 8),
    "nickname": (0x8014CF8C, 12),
}
BLOOD_INDEX_ADDR = 0x8014D06C
BLOOD_ROWS_ADDR = 0x8014D07C
BLOOD_TYPES = {"A": 1, "B": 2, "AB": 3, "O": 0}
ROLLED_BLOOD = ("A", "B", "AB")
DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
SHIORI = 0
# Each rule matches the listed names, then writes one value to every stat.
SPECIAL_NAMES = (
    ({"nickname": 0x8014B5C0}, 573),
    ({"surname": 0x8014B5DC, "given_name": 0x8014B5E4, "nickname": 0x8014B5EC}, 0),
    ({"surname": 0x8014B5F8, "given_name": 0x8014B600, "nickname": 0x8014B608}, 999),
)


class PlayerError(Exception):
    pass


def overlay_text(overlay: bytes, address: int) -> str:
    raw = strings.read_cstring(overlay, address - OVERLAY_BASE)
    return raw.decode("cp932")


def load_tables(image: disc.DiscImage) -> dict:
    overlay = image.read_file(OVERLAY_PATH)
    word = struct.unpack_from("<I", overlay, CONFIRM_ADDR - OVERLAY_BASE)[0]
    if word != CONFIRM_WORD:
        raise PlayerError("NAME_ENT confirm step is missing from this dump")
    index_at = BLOOD_INDEX_ADDR - OVERLAY_BASE
    rows_at = BLOOD_ROWS_ADDR - OVERLAY_BASE
    return {
        "defaults": {
            key: [overlay_text(overlay, start + i * stride) for i in range(DEFAULT_COUNT)]
            for key, (start, stride) in DEFAULT_POOLS.items()
        },
        "blood_index": list(overlay[index_at : index_at + 16]),
        "blood_rows": [list(overlay[rows_at + i * 3 : rows_at + i * 3 + 3]) for i in range(4)],
        "special": [
            ({key: overlay_text(overlay, address) for key, address in names.items()}, value)
            for names, value in SPECIAL_NAMES
        ],
    }


def clean_name(value: str) -> str:
    """Drop blank cells, as the dump confirm step does, but keep inner PC spaces."""
    return value.replace("\u3000", "").strip()


def parse_birthday(text: str) -> tuple[int, int]:
    parts = text.split("-")
    if len(parts) != 2 or not all(part.strip().isdecimal() for part in parts):
        raise PlayerError(f"birthday must be MM-DD: {text}")
    month, day = (int(part) for part in parts)
    check_birthday((month, day))
    return month, day


def check_birthday(birthday: tuple[int, int]) -> None:
    month, day = birthday
    if not 1 <= month <= 12 or not 1 <= day <= DAYS[month - 1]:
        raise PlayerError(f"birthday out of range: {month:02d}-{day:02d}")


def roll_birthday(rng: random.Random) -> tuple[int, int]:
    month = rng.randrange(12) + 1
    return month, min(rng.randrange(31) + 1, DAYS[month - 1])


def make_profile(
    tables: dict,
    rng: random.Random,
    surname: str = "",
    given_name: str = "",
    nickname: str = "",
    birthday: tuple[int, int] | None = None,
    blood: str | None = None,
    shiori_birthday: tuple[int, int] | None = None,
    shiori_blood: str | None = None,
) -> dict:
    profile = {"surname": surname, "given_name": given_name, "nickname": nickname}
    for key, value in profile.items():
        pool = tables["defaults"][key]
        profile[key] = clean_name(value) or pool[rng.randrange(len(pool))]
    profile["birthday"] = list(birthday or roll_birthday(rng))
    profile["blood"] = blood or rng.choice(ROLLED_BLOOD)
    profile["shiori_birthday"] = list(shiori_birthday or roll_birthday(rng))
    profile["shiori_blood"] = shiori_blood or rng.choice(ROLLED_BLOOD)
    check_profile(profile)
    return profile


def check_profile(profile: dict) -> None:
    for key in ("surname", "given_name", "nickname"):
        if not isinstance(profile.get(key), str) or not profile[key]:
            raise PlayerError(f"profile has no {key}")
    for key in ("birthday", "shiori_birthday"):
        value = profile.get(key)
        if not isinstance(value, list) or [type(part) for part in value] != [int, int]:
            raise PlayerError(f"profile has no {key}")
        check_birthday(tuple(value))
    for key in ("blood", "shiori_blood"):
        if profile.get(key) not in BLOOD_TYPES:
            raise PlayerError(f"unknown blood type: {profile.get(key)}")


def shiori_start(tables: dict, profile: dict) -> dict:
    """Shiori's starting fields. Offsets are Confirmed; their meaning is not."""
    column = BLOOD_TYPES[profile["shiori_blood"]]
    row = tables["blood_index"][BLOOD_TYPES[profile["blood"]] * 4 + column] - 1
    field_1c2, field_1be, field_1c6 = tables["blood_rows"][row]
    month, day = profile["shiori_birthday"]
    return {
        "field_1c2": field_1c2,
        "field_1be": field_1be,
        "field_1c6": field_1c6,
        "cycle": (day * 3 + month) % 11,
    }


def start_stats(tables: dict, profile: dict) -> list[int]:
    values = stats_mod.start_stats()
    for names, value in tables["special"]:
        if all(profile[key] == text for key, text in names.items()):
            values = [value << stats_mod.FIXED_SHIFT] * len(values)
    return values
