"""Rev 4 club practice-match loops from RENSYU.EXN.

Confirmed on the local Rev 4 dump: the overlay loads at `0x80132000`.
Club nibble `0x800E6244 >> 12` selects slots 0-4 for clubs 6-10.
Those slots load `SIAI_Y.BIN`, `SIAI_F.BIN`, `SIAI_T.BIN`, `SIAI_S.BIN`,
and `SIAI_B.BIN`. `SIAI_TX.BIN` day lines name those clubs baseball,
soccer, tennis, swimming, and basketball. Each club record is two
halfwords at `0x800E67BC + club * 4`: strength, then a win count whose
low nibble indexes the threshold table at `0x80134378`. Mode `0x8013325C`
sets the result tier from strength minus that threshold. A tier of 3 or
more wins. The beat shuffle calls BIOS `rand` at `0x800ADF80`; the host
RNG stands in for that call. Win writes girl field `0x1BE` +2 for girls
0-12 and advances the win nibble. Loss writes guts `0x800E626A` +10 and
stress `0x800E626E` +10. Partner field `0x1C2` +2 runs when the partner
byte is not `0xFF`. The overlay never reads the pad itself.

`0x80132000` points the dialogue at `SIAI_TX.BIN` groups `0x801E990C` and
kinds `0x801E9C40`. Group `slot` names the club, `5 + wins` the opponent,
and 16 starts the match. `0x801336AC` plays the five beats, or only the
first for club 9. Group 17 or `18 + wins` reports the result, and groups
29 to 36 give the player's reaction.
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
import taiiku

OVERLAY_PATH = "/CDROM/EXEDIR/RENSYU.EXN"
OVERLAY_BASE = 0x80132000
THRESHOLD_ADDR = 0x80134378
THRESHOLD_COUNT = 11
CLUB_RECORD = 0x800E67BC
GUTS_START = 5
STRESS_START = 0
WIN_TIER = 3
PARTNER_NONE = 0xFF
GIRL_REWARD_COUNT = 13
TEXT_PATH = "/CDROM/SHIAI/SIAI_TX.BIN"
GROUPS, KINDS = 0x801E990C, 0x801E9C40
OPPONENT_GROUP, START_GROUP, WIN_GROUP, LOSS_GROUP = 5, 16, 17, 18

# Club nibble, slot, bank, LBA, sector count. Confirmed from RENSYU loads
# and the SIAI_TX day lines.
CLUBS = (
    ("baseball", 6, 0, "/CDROM/SHIAI/SIAI_Y.BIN", 0xB03E, 0x1B),
    ("soccer", 7, 1, "/CDROM/SHIAI/SIAI_F.BIN", 0xAFE7, 0x1A),
    ("tennis", 8, 2, "/CDROM/SHIAI/SIAI_T.BIN", 0xB01C, 0x1B),
    ("swim", 9, 3, "/CDROM/SHIAI/SIAI_S.BIN", 0xB001, 0x1B),
    ("basketball", 10, 4, "/CDROM/SHIAI/SIAI_B.BIN", 0xAFCC, 0x1B),
)
CLUB_BY_NAME = {name: item for item in CLUBS for name in (item[0],)}


class RensyuError(Exception):
    pass


def load_overlay(image: disc.DiscImage) -> bytes:
    data = image.read_file(OVERLAY_PATH)
    if len(data) != 196608:
        raise RensyuError(f"unexpected RENSYU.EXN size: {len(data)}")
    return data


def read_thresholds(overlay: bytes) -> list[int]:
    offset = THRESHOLD_ADDR - OVERLAY_BASE
    end = offset + THRESHOLD_COUNT * 2
    if offset < 0 or end > len(overlay):
        raise RensyuError("threshold table is outside RENSYU.EXN")
    return [struct.unpack_from("<H", overlay, offset + index * 2)[0] for index in range(THRESHOLD_COUNT)]


def signed16(value: int) -> int:
    value &= 0xFFFF
    return value - 0x10000 if value >= 0x8000 else value


def result_tier(diff: int) -> int:
    """Mode `0x801332E8` buckets the signed strength gap."""
    if diff < -0x1E:
        return 0
    if diff < -0x14:
        return 1
    if diff < -0x0A:
        return 1
    if diff < 0:
        return 2
    if diff >= 0x1E:
        return 5
    if diff >= 0x14:
        return 4
    if diff >= 0x0A:
        return 4
    return 3


def reaction_group(diff: int) -> int:
    """Mode `0x801337F0` picks the player's reaction from the strength gap."""
    if diff < 0:
        return 29 + sum(diff >= edge for edge in (-30, -20, -10))
    return 33 + sum(diff >= edge for edge in (10, 20, 30))


def bios_rand(rng: random.Random) -> int:
    """Host stand-in for BIOS rand. PSX rand returns 0..32767."""
    return rng.randrange(0x8000)


def beat_sequence(tier: int, club: int, rng: random.Random) -> list[int]:
    """Mode `0x801333E4` builds five beat flags; club 9 plays only the first."""
    beats = [0, 0, 0, 0, 0]
    for index in range(tier):
        if index < len(beats):
            beats[index] = 1
    swaps = bios_rand(rng) & 0xF
    if tier >= WIN_TIER:
        beats[0], beats[4] = beats[4], beats[0]
    for _ in range(swaps):
        left = bios_rand(rng) & 0x3
        right = bios_rand(rng) & 0x3
        beats[left], beats[right] = beats[right], beats[left]
    if club == 9:
        return [1 if tier >= WIN_TIER else 0]
    return beats


def new_game_records() -> list[dict]:
    """New-game init clears `0x800E67BC` for 0x30 bytes."""
    return [{"club": club, "strength": 0, "wins": 0} for club in range(12)]


def play_match(
    overlay: bytes,
    club_name: str,
    records: list[dict] | None = None,
    girls: list[dict] | None = None,
    guts: int = GUTS_START,
    stress: int = STRESS_START,
    partner: int = PARTNER_NONE,
    seed: int = 1,
) -> dict:
    if club_name not in CLUB_BY_NAME:
        raise RensyuError(f"unknown practice-match club: {club_name}")
    _name, club, slot, bank, lba, sectors = CLUB_BY_NAME[club_name]
    records = new_game_records() if records is None else [dict(item) for item in records]
    if len(records) < 11:
        raise RensyuError("club records are incomplete")
    record = records[club]
    strength = int(record["strength"]) & 0xFFFF
    wins = int(record["wins"]) & 0xF
    thresholds = read_thresholds(overlay)
    if wins >= len(thresholds):
        raise RensyuError(
            "win count is past the 11 copied thresholds; the original stack read is not Confirmed"
        )
    diff = signed16(strength - thresholds[wins])
    tier = result_tier(diff)
    won = tier >= WIN_TIER
    beats = beat_sequence(tier, club, random.Random(seed))
    girls = taiiku.new_game_girls() if girls is None else girls
    guts_delta = 0
    stress_delta = 0
    girl_1be = 0
    partner_1c2 = 0
    if won:
        record["wins"] = (wins + 1) & 0xF
        for girl in girls[:GIRL_REWARD_COUNT]:
            girl["field_1be"] += 2
        girl_1be = 2
    else:
        guts_delta = min(10, stats_mod.STAT_MAX - guts)
        stress_delta = min(10, stats_mod.STAT_MAX - stress)
        guts += guts_delta
        stress += stress_delta
    if partner != PARTNER_NONE:
        if not 0 <= partner < len(girls):
            raise RensyuError(f"partner is outside the girl records: {partner}")
        girls[partner]["field_1c2"] += 2
        partner_1c2 = 2
    return {
        "club": club_name,
        "club_nibble": club,
        "slot": slot,
        "bank": bank,
        "lba": lba,
        "sectors": sectors,
        "strength": strength,
        "wins_before": wins,
        "wins_after": record["wins"],
        "threshold": thresholds[wins],
        "diff": diff,
        "tier": tier,
        "won": won,
        "beats": beats,
        "groups": [
            slot,
            OPPONENT_GROUP + wins,
            START_GROUP,
            WIN_GROUP if won else LOSS_GROUP + wins,
            reaction_group(diff),
        ],
        "guts": guts,
        "stress": stress,
        "guts_delta": guts_delta,
        "stress_delta": stress_delta,
        "girl_1be": girl_1be,
        "partner": partner,
        "partner_1c2": partner_1c2,
        "records": records,
        "girls": girls,
        "finished": True,
    }
