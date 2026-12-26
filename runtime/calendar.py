"""Rev 4 calendar kept from dump executable evidence.

Confirmed on the local Rev 4 dump: new-game init writes year 95, month 4,
day 4, weekday 1. Weekday 0 is Monday and 6 is Sunday. Day advance uses
31/30-day months, February 28, and February 29 when the year byte is 96.
"""
from __future__ import annotations

START_YEAR = 95
START_MONTH = 4
START_DAY = 4
START_WEEKDAY = 1
WEEKDAY_KEYS = ("moon", "fire", "water", "wood", "metal", "earth", "sun")
MONTH_LENGTHS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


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
