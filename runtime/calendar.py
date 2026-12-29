"""Rev 4 calendar kept from dump executable evidence.

Confirmed on the local Rev 4 dump: new-game init writes year 95, month 4,
day 4, weekday 1. Weekday 0 is Monday and 6 is Sunday. Day advance uses
31/30-day months, February 28, and February 29 when the year byte is 96.
Month day-types come from `FUKUTEST/CALROM.NBN` at LBA `0x9B94`. Day type
4 starts sports day. Those days are 95-06-03, 96-06-01, and 97-06-07.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import disc

START_YEAR = 95
START_MONTH = 4
START_DAY = 4
START_WEEKDAY = 1
WEEKDAY_KEYS = ("moon", "fire", "water", "wood", "metal", "earth", "sun")
MONTH_LENGTHS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
CALROM_PATH = "/CDROM/FUKUTEST/CALROM.NBN"
CALROM_BASE = 0x801A0000
CALROM_INDEX_BIAS = 0x478
CALROM_MONTHS = 35
SPORTS_DAY_TYPE = 4


class CalendarError(Exception):
    pass


def month_length(year: int, month: int) -> int:
    if month < 1 or month > 12:
        raise CalendarError(f"month out of range: {month}")
    if month == 2 and year == 96:
        return 29
    return MONTH_LENGTHS[month - 1]


def start_date() -> dict:
    return {
        "year": START_YEAR,
        "month": START_MONTH,
        "day": START_DAY,
        "weekday": START_WEEKDAY,
        "elapsed": 0,
    }


def weekday_key(weekday: int) -> str:
    if weekday < 0 or weekday > 6:
        raise CalendarError(f"weekday out of range: {weekday}")
    return WEEKDAY_KEYS[weekday]


def is_holiday(weekday: int) -> bool:
    # Highly likely: the date plate special-cases weekday 5 and 6.
    return weekday >= 5


def format_date(state: dict) -> str:
    return f"{state['year']:02d}-{state['month']:02d}-{state['day']:02d}"


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def load_day_types(image: disc.DiscImage) -> dict:
    """Read each month's day-type bytes from the dump calendar file."""
    data = image.read_file(CALROM_PATH)
    pointers = [_u32(data, index * 4) for index in range(CALROM_MONTHS + 1)]
    table = {}
    for year in range(95, 99):
        for month in range(1, 13):
            index = year * 12 + month - CALROM_INDEX_BIAS
            if index < 0 or index >= CALROM_MONTHS:
                continue
            offset = pointers[index] - CALROM_BASE
            days = data[offset + 0x2000]
            weekday = data[offset + 0x2004]
            if days != month_length(year, month):
                raise CalendarError(f"calendar length mismatch for {year:02d}-{month:02d}")
            types = []
            for day in range(days):
                field = offset + 0x2008 + days * 4 + day * 4
                types.append(_u32(data, field) & 0xFF)
            table[(year, month)] = {
                "days": days,
                "weekday": weekday,
                "types": types,
            }
    return table


def day_type(table: dict, date: dict) -> int | None:
    month = table.get((int(date["year"]), int(date["month"])))
    if month is None:
        return None
    day = int(date["day"])
    if day < 1 or day > month["days"]:
        raise CalendarError(f"day out of range: {day}")
    return month["types"][day - 1]


def is_sports_day(table: dict, date: dict) -> bool:
    return day_type(table, date) == SPORTS_DAY_TYPE


def advance(state: dict) -> dict:
    year = int(state["year"])
    month = int(state["month"])
    day = int(state["day"]) + 1
    weekday = (int(state["weekday"]) + 1) % 7
    elapsed = int(state.get("elapsed", 0)) + 1
    if day > month_length(year, month):
        day = 1
        month += 1
        if month > 12:
            month = 1
            year += 1
    return {
        "year": year,
        "month": month,
        "day": day,
        "weekday": weekday,
        "elapsed": elapsed,
    }
