"""Rev 4 minigame catalogue and first dump-backed menus.

Confirmed on the local Rev 4 dump: sports-day text lives in
`TAIIKU/TAI_TX.BIN` and uses the `0x71` choice separator; club practice
match text lives in `SHIAI/SIAI_TX.BIN`; TwinBee instructions live in
`BUNKA/TWINBEE.BIN`; `TACO.EXN` holds GAME START, SCORES, and GAME OVER.
Spoon-relay, scavenger, three-legged, and ball-roll physics come from
`TAIIKU.EXN`. Scavenger results write dump girl fields, then the
aftermath leaves the event. Practice matches load `RENSYU.EXN` and
resolve each club from the club record, threshold table, and result
writes in that overlay. Folk dance runs from `TAIIKU.EXN`. The festival
and shooter loops in `FESTIVAL_GAMES` each run from their own overlay.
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

import dance
import disc
import festival
import fortune
import goldfish
import serifu
import rpg_battle
import shooting
import strings
import taco
import rensyu
import twinbee
import taiiku
import tama

CHOICE_BREAK = 0x71
SPORTS_DAY_PATH = "/CDROM/TAIIKU/TAI_TX.BIN"
SPORTS_DAY_SOURCE = "TAIIKU/TAI_TX.BIN"
PRACTICE_PATH = "/CDROM/SHIAI/SIAI_TX.BIN"
PRACTICE_SOURCE = "SHIAI/SIAI_TX.BIN"
TWINBEE_PATH = "/CDROM/BUNKA/TWINBEE.BIN"
TWINBEE_SOURCE = "BUNKA/TWINBEE.BIN"
DANCE_PATH = "/CDROM/TAIIKU/F_DANCE.BIN"
DANCE_SOURCE = "TAIIKU/F_DANCE.BIN"
FORTUNE_PATH = "/CDROM/BUNKA/URANAI.BIN"
TACO_PATH = "/CDROM/EXEDIR/TACO.EXN"
TACO_SOURCE = "EXEDIR/TACO.EXN"

SPORTS_DAY_PROMPT = 0x0000
SPORTS_DAY_MENU_A = 0x002E
SPORTS_DAY_MENU_B = 0x0062
SPORTS_DAY_PAD = 0x008E
SPORTS_DAY_PAD_ASK = 0x00C2
SPORTS_DAY_READY = 0x00E2
SPORTS_DAY_SICK = 0x011E

PRACTICE_CLUBS = (
    ("baseball", 0x0000),
    ("soccer", 0x0021),
    ("tennis", 0x0048),
    ("swim", 0x0070),
    ("basketball", 0x0094),
)
PRACTICE_OPPONENT = 0x00C0
PRACTICE_START = 0x022C

TWINBEE_OFFSETS = (0x0000, 0x0030, 0x0080, 0x009C, 0x00B4, 0x00C8, 0x00DC, 0x010C, 0x0150)
TACO_MENU = (0x2B640, 0x2B64C, 0x2B658, 0x2B664, 0x2B670)
TACO_END = (0x2B9B0, 0x2B9C4, 0x2B9D0)

CATALOGUE = (
    {
        "id": "sports-day",
        "overlay": "/CDROM/EXEDIR/TAIIKU.EXN",
        "overlay_map": "confirmed",
        "text": SPORTS_DAY_PATH,
        "files": (
            SPORTS_DAY_PATH,
            "/CDROM/TAIIKU/SPOON.BIN",
            "/CDROM/TAIIKU/KARI.BIN",
            "/CDROM/TAIIKU/NININ.BIN",
            "/CDROM/TAIIKU/TAMA.BIN",
        ),
        "rules": "spoon_scavenger_ninin_tama",
    },
    {
        "id": "folk-dance",
        "overlay": "/CDROM/EXEDIR/TAIIKU.EXN",
        "overlay_map": "confirmed",
        "text": DANCE_PATH,
        "files": (DANCE_PATH,),
        "rules": "folk_dance",
    },
    {
        "id": "practice-match",
        "overlay": "/CDROM/EXEDIR/RENSYU.EXN",
        "overlay_map": "confirmed",
        "text": PRACTICE_PATH,
        "files": (
            PRACTICE_PATH,
            "/CDROM/SHIAI/SIAI_Y.BIN",
            "/CDROM/SHIAI/SIAI_F.BIN",
            "/CDROM/SHIAI/SIAI_T.BIN",
            "/CDROM/SHIAI/SIAI_S.BIN",
            "/CDROM/SHIAI/SIAI_B.BIN",
        ),
        "rules": "five_club_matches",
    },
    {
        "id": "twinbee",
        "overlay": twinbee.OVERLAY_PATH,
        "overlay_map": "confirmed",
        "text": TWINBEE_PATH,
        "files": (TWINBEE_PATH, twinbee.OVERLAY_PATH),
        "rules": "twinbee_time_attack",
    },
    {
        "id": "fortune",
        "overlay": fortune.OVERLAY_PATH,
        "overlay_map": "confirmed",
        "text": FORTUNE_PATH,
        "files": (FORTUNE_PATH,),
        "rules": "blood_compatibility",
    },
    {
        "id": "goldfish",
        "overlay": goldfish.OVERLAY_PATH,
        "overlay_map": "confirmed",
        "text": None,
        "files": ("/CDROM/EN_GAME/KINGYO.BIN", "/CDROM/EN_GAME/KINGYO.NBN"),
        "rules": "goldfish_scooping",
    },
    {
        "id": "shooting",
        "overlay": shooting.OVERLAY_PATH,
        "overlay_map": "confirmed",
        "text": "/CDROM/SERIFU/DATE_FU.BIN",
        "files": ("/CDROM/EN_GAME/SHATEKI.BIN", "/CDROM/EXEDIR/DATE.EXN"),
        "rules": "shooting_gallery",
    },
    {
        "id": "rpg-battle",
        "overlay": rpg_battle.OVERLAY_PATH,
        "overlay_map": "confirmed",
        "text": rpg_battle.OVERLAY_PATH,
        "files": (
            "/CDROM/EXEDIR/RPG_BAT.EXN",
            "/CDROM/VAB_SEQ/RPG_BTL.SEQ",
            "/CDROM/BATTLE/VS_ROBO.BIN",
            "/CDROM/BATTLE/VS_UFO.BIN",
        ),
        "rules": "rpg_battle",
    },
    {
        "id": "taco",
        "overlay": TACO_PATH,
        "overlay_map": "confirmed",
        "text": TACO_PATH,
        "files": (TACO_PATH, *taco.POSE_FILES, "/CDROM/TACO/TAKO.TMD", "/CDROM/TACO/JIKI.TMD"),
        "rules": "taco_shooter",
    },
)


FESTIVAL_GAMES = {
    "folk-dance": (
        dance.play,
        "folk dance picks three eligible girls from TAIIKU.EXN and plays F_DANCE.BIN; "
        "it ends at once with fewer than three eligible girls",
    ),
    "twinbee": (
        twinbee.play,
        "TwinBee time attack runs the four TT.EXN stages and bosses; "
        "the result is the number of bosses beaten",
    ),
    "fortune": (
        fortune.play,
        "fortune pairs the player with a girl and reads the BUNKASAI.EXN blood table; "
        "--choice picks the girl and --event brings a companion",
    ),
    "goldfish": (
        goldfish.play,
        "goldfish scooping runs the EN_NICHI.EXN pond until the scoop tears; "
        "the result is the number of fish caught",
    ),
    "shooting": (
        shooting.play,
        "shooting gallery fires five shots at the EN_NICHI.EXN prizes; "
        "--partner picks the girl who reacts to the result",
    ),
    "rpg-battle": (
        rpg_battle.play,
        "RPG battle runs the RPG_BAT.EXN fight; --choice 1 to 7 picks the battle, "
        "--partner the companion, and --event 0 to 11 a club skill",
    ),
    "taco": (
        taco.play,
        "TACO runs the three TACO.EXN stages and bosses within 18000 frames; "
        "the result is the ending and the tallied score",
    ),
}


class MinigameError(Exception):
    pass


def require_files(image: disc.DiscImage, paths: tuple[str | None, ...]) -> None:
    for path in paths:
        if path:
            image.read_file(path)


def catalogue(image: disc.DiscImage) -> list[dict]:
    found = []
    for item in CATALOGUE:
        require_files(image, (item["overlay"], item["text"], *item["files"]))
        found.append(
            {
                "id": item["id"],
                "overlay": item["overlay"],
                "overlay_map": item["overlay_map"],
                "text": item["text"],
                "files": list(item["files"]),
                "rules": item["rules"],
            }
        )
    return found


def strip_prefix(raw: bytes) -> bytes:
    body = raw
    if body.startswith(b"\x1f\x80"):
        body = body[2:]
    marker = body.find(b"\x1e\x80")
    if 0 <= marker <= 6:
        body = body[marker + 2 :]
    if body.startswith(b"\x80") and len(body) > 1 and 0x20 <= body[1] <= 0x7E:
        body = body[1:]
    while body and body[0] < 0x20:
        body = body[1:]
    return body


def decode_display(raw: bytes) -> str:
    body = strip_prefix(raw)
    parts: list[str] = []
    current = bytearray()
    index = 0
    while index < len(body):
        byte = body[index]
        if byte == CHOICE_BREAK:
            if current:
                parts.append(bytes(current).decode("shift_jis"))
                current.clear()
            parts.append(" / ")
            index += 1
            continue
        if strings.SJIS_LEAD(byte) and index + 1 < len(body) and strings.SJIS_TRAIL(body[index + 1]):
            current.extend(body[index : index + 2])
            index += 2
            continue
        current.append(byte)
        index += 1
    if current:
        parts.append(bytes(current).decode("shift_jis"))
    return "".join(parts).strip()


def resolve_bank_string(
    source: str,
    data: bytes,
    offset: int,
    dictionary: dict[str, dict],
) -> dict:
    raw = strings.read_cstring(data, offset)
    sid = strings.string_id(source, offset, raw)
    source_sha256 = serifu.sha256_hex(raw)
    entry = dictionary.get(sid) or {}
    recorded = entry.get("source_sha256")
    if recorded and recorded != source_sha256:
        raise strings.StringError(f"dictionary entry {sid} is stale for this dump")
    english = str(entry.get("english", "")).strip()
    fallback = not english
    text = decode_display(raw) if fallback else english
    return {
        "id": sid,
        "path": source,
        "offset": f"0x{offset:06x}",
        "language": "ja" if fallback else "en",
        "fallback": fallback,
        "text": text,
        "source_sha256": source_sha256,
        "raw_has_choice": CHOICE_BREAK in raw,
    }


def choice_parts(data: bytes, offset: int, resolved: dict) -> list[str]:
    if not resolved["fallback"] and " / " in resolved["text"]:
        return [part.strip() for part in resolved["text"].split(" / ") if part.strip()]
    raw = strings.read_cstring(data, offset)
    body = strip_prefix(raw)
    parts: list[str] = []
    current = bytearray()
    index = 0
    while index < len(body):
        byte = body[index]
        if byte == CHOICE_BREAK:
            if current:
                parts.append(bytes(current).decode("shift_jis"))
                current.clear()
            index += 1
            continue
        if strings.SJIS_LEAD(byte) and index + 1 < len(body) and strings.SJIS_TRAIL(body[index + 1]):
            current.extend(body[index : index + 2])
            index += 2
            continue
        current.append(byte)
        index += 1
    if current:
        parts.append(bytes(current).decode("shift_jis"))
    return parts


def load_lines(
    image: disc.DiscImage,
    path: str,
    source: str,
    offsets: tuple[int, ...],
    dictionary: dict[str, dict],
) -> list[dict]:
    data = image.read_file(path)
    return [resolve_bank_string(source, data, offset, dictionary) for offset in offsets]


def load_sports_day(
    image: disc.DiscImage,
    dictionary: dict[str, dict],
    choice: int | None = None,
    mash_every: int = 8,
    sports: int = taiiku.NEW_GAME_SPORTS,
    run_race: bool = True,
    event: int | None = None,
    condition: int = 0,
    girls: list[dict] | None = None,
    partner: int = 0,
) -> dict:
    data = image.read_file(SPORTS_DAY_PATH)
    prompt = resolve_bank_string(SPORTS_DAY_SOURCE, data, SPORTS_DAY_PROMPT, dictionary)
    menu_a = resolve_bank_string(SPORTS_DAY_SOURCE, data, SPORTS_DAY_MENU_A, dictionary)
    menu_b = resolve_bank_string(SPORTS_DAY_SOURCE, data, SPORTS_DAY_MENU_B, dictionary)
    pad = resolve_bank_string(SPORTS_DAY_SOURCE, data, SPORTS_DAY_PAD, dictionary)
    pad_ask = resolve_bank_string(SPORTS_DAY_SOURCE, data, SPORTS_DAY_PAD_ASK, dictionary)
    ready = resolve_bank_string(SPORTS_DAY_SOURCE, data, SPORTS_DAY_READY, dictionary)
    sick = resolve_bank_string(SPORTS_DAY_SOURCE, data, SPORTS_DAY_SICK, dictionary)
    choices_a = choice_parts(data, SPORTS_DAY_MENU_A, menu_a)
    choices_b = choice_parts(data, SPORTS_DAY_MENU_B, menu_b)
    selected = None
    menu = "a"
    if choice is not None:
        if choice < 0 or choice >= len(choices_a):
            raise MinigameError(f"sports-day choice out of range: {choice}")
        selected = choices_a[choice]
        if choice == 2:
            menu = "b"
            selected = None
    if event is not None:
        if choice != 2:
            raise MinigameError("sports-day --event needs --choice 2")
        if event < 0 or event >= len(choices_b):
            raise MinigameError(f"sports-day event out of range: {event}")
        menu = "b"
        selected = choices_b[event]
    played_race = None
    rules = "spoon_scavenger_ninin_tama"
    note = (
        "sports-day menus load from the dump; spoon relay, scavenger, "
        "three-legged, and ball rolling use TAIIKU physics; scavenger "
        "runs the dump intro, borrow walk, return stretch, results, and aftermath"
    )
    team = {"sports": sports, "mash_every": mash_every, "condition": condition, "girls": girls}
    if run_race and choice in (0, 1):
        if choice == 0:
            played_race = taiiku.run_spoon(image, **team)
            rules = "spoon_run"
        else:
            played_race = taiiku.run_scavenger(image, **team)
            rules = "scavenger_intro_borrow_return_results"
        note = played_race["note"]
    elif run_race and choice == 2 and event == 0:
        played_race = taiiku.run_ninin(image, **team)
        rules = "ninin_run"
        note = played_race["note"]
    elif run_race and choice == 2 and event == 1:
        played_race = tama.run_tama(image, partner=partner, **team)
        rules = "tama_run"
        note = played_race["note"]
    payload = {
        "id": "sports-day",
        "prompt": prompt,
        "menu_a": menu_a,
        "menu_b": menu_b,
        "choices_a": choices_a,
        "choices_b": choices_b,
        "pad": pad,
        "pad_ask": pad_ask,
        "ready": ready,
        "sick": sick,
        "choice": choice,
        "event": event,
        "selected": selected,
        "menu": menu,
        "rules": rules,
        "overlay": "/CDROM/EXEDIR/TAIIKU.EXN",
        "overlay_map": "confirmed",
        "text": SPORTS_DAY_PATH,
        "note": note,
    }
    if played_race is not None:
        payload["race"] = played_race
    return payload


def load_practice_match(
    image: disc.DiscImage,
    dictionary: dict[str, dict],
    club: str = "baseball",
    girls: list[dict] | None = None,
    guts: int = rensyu.GUTS_START,
    stress: int = rensyu.STRESS_START,
    records: list[dict] | None = None,
    partner: int = rensyu.PARTNER_NONE,
    seed: int = 1,
    run_match: bool = True,
) -> dict:
    clubs = dict(PRACTICE_CLUBS)
    if club not in clubs:
        raise MinigameError(f"unknown practice-match club: {club}")
    data = image.read_file(PRACTICE_PATH)
    day = resolve_bank_string(PRACTICE_SOURCE, data, clubs[club], dictionary)
    opponent = resolve_bank_string(PRACTICE_SOURCE, data, PRACTICE_OPPONENT, dictionary)
    start = resolve_bank_string(PRACTICE_SOURCE, data, PRACTICE_START, dictionary)
    overlay = rensyu.load_overlay(image)
    bank = rensyu.CLUB_BY_NAME[club][3]
    image.read_file(bank)
    payload = {
        "id": "practice-match",
        "club": club,
        "lines": [day, opponent, start],
        "rules": "five_club_matches",
        "overlay": rensyu.OVERLAY_PATH,
        "overlay_map": "confirmed",
        "text": PRACTICE_PATH,
        "bank": bank,
        "note": (
            "practice-match text loads from the dump; RENSYU.EXN resolves the "
            "club record against the threshold table and writes the dump rewards"
        ),
    }
    if run_match:
        try:
            payload["match"] = rensyu.play_match(
                overlay,
                club,
                records=records,
                girls=girls,
                guts=guts,
                stress=stress,
                partner=partner,
                seed=seed,
            )
        except rensyu.RensyuError as exc:
            raise MinigameError(str(exc)) from exc
        payload["girls"] = payload["match"]["girls"]
    return payload


def load_twinbee(image: disc.DiscImage, dictionary: dict[str, dict]) -> dict:
    return {
        "id": "twinbee",
        "lines": load_lines(image, TWINBEE_PATH, TWINBEE_SOURCE, TWINBEE_OFFSETS, dictionary),
        "rules": "not_confirmed",
        "overlay": "/CDROM/EXEDIR/BUNKASAI.EXN",
        "overlay_map": "highly_likely",
        "text": TWINBEE_PATH,
        "note": "TwinBee instructions load from the dump; the shooter loop is not Confirmed",
    }


def load_taco(image: disc.DiscImage, dictionary: dict[str, dict]) -> dict:
    data = image.read_file(TACO_PATH)
    menu = [resolve_bank_string(TACO_SOURCE, data, offset, dictionary) for offset in TACO_MENU]
    ending = [resolve_bank_string(TACO_SOURCE, data, offset, dictionary) for offset in TACO_END]
    return {
        "id": "taco",
        "lines": menu + ending,
        "rules": "taco_shooter",
        "overlay": TACO_PATH,
        "overlay_map": "confirmed",
        "text": TACO_PATH,
        "note": "TACO menu and ending labels load from the overlay",
    }


def load_files_only(name: str) -> dict:
    return {
        "id": name,
        "rules": "not_confirmed",
        "note": "dump files load; the original loop is not Confirmed",
    }


def load_festival(name: str, ctx: festival.Context) -> dict:
    entry = next(item for item in CATALOGUE if item["id"] == name)
    run, note = FESTIVAL_GAMES[name]
    try:
        result = run(ctx)
    except festival.FestivalError as exc:
        raise MinigameError(str(exc)) from exc
    return {
        "id": name,
        "lines": result["lines"],
        "rules": entry["rules"],
        "overlay": entry["overlay"],
        "overlay_map": entry["overlay_map"],
        "text": entry["text"],
        "note": note,
        "festival": result,
        "girls": result["girls"],
    }


def load_minigame(
    image: disc.DiscImage,
    dictionary: dict[str, dict],
    name: str | None = None,
    choice: int | None = None,
    club: str = "baseball",
    mash_every: int = 8,
    sports: int = taiiku.NEW_GAME_SPORTS,
    run_race: bool = True,
    event: int | None = None,
    condition: int = 0,
    girls: list[dict] | None = None,
    partner: int = 0,
    guts: int = rensyu.GUTS_START,
    stress: int = rensyu.STRESS_START,
    seed: int = 1,
    stats: list[int] | None = None,
    profile: dict | None = None,
    club_index: int = 0,
    driver=None,
) -> dict:
    games = catalogue(image)
    if not name or name == "catalogue":
        return {
            "id": "catalogue",
            "games": games,
            "rules": "not_confirmed",
            "note": "Rev 4 minigame files are on the dump; spoon relay, scavenger, three-legged, ball rolling, the five club practice matches, and "
            + ", ".join(FESTIVAL_GAMES)
            + " can finish",
        }
    known = {item["id"] for item in games}
    if name not in known:
        raise MinigameError(f"unknown minigame: {name}")
    if name == "sports-day":
        played = load_sports_day(
            image,
            dictionary,
            choice,
            mash_every=mash_every,
            sports=sports,
            run_race=run_race,
            event=event,
            condition=condition,
            girls=girls,
            partner=partner,
        )
    elif name == "practice-match":
        played = load_practice_match(
            image,
            dictionary,
            club,
            girls=girls,
            guts=guts,
            stress=stress,
            partner=rensyu.PARTNER_NONE,
            seed=seed,
            run_match=True,
        )
    elif name in FESTIVAL_GAMES:
        ctx = festival.Context(
            image,
            dictionary,
            girls=girls,
            stats=stats,
            profile=profile,
            seed=seed,
            choice=choice,
            partner=partner,
            club_index=club_index,
            mash_every=mash_every,
        )
        ctx.driver = driver
        ctx.event = event
        ctx.picker = getattr(driver, "pick", None)
        played = load_festival(name, ctx)
    else:
        played = load_files_only(name)
    played["games"] = games
    return played
