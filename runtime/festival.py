"""Shared Rev 4 helpers for the festival minigames.

Confirmed on the local Rev 4 dump: overlays load at `0x80132000`.
Dialogue banks use a group table of line-pointer arrays and a kind table
of byte arrays; kind 255 ends a group. `0x80051A98` grades a girl from
friendship `0x80052CB8` and affection `0x80052678`, which scale girl
fields `0x1C2` and `0x1BE` by per-girl EXE bytes and add stat modifiers.
`0x80084718` fills the name buffers that `P` and `G` insert.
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
import player
import serifu
import stats as stats_mod
import strings
import taiiku

OVERLAY_BASE = 0x80132000
OVERLAY_SIZE = 196608
EXE_BASE = 0x80041000
BANK_BASE = 0x801E8000
GROUP_END = 255
CHOICE_BREAK = 0x71

PAD_UP = 0x1000
PAD_RIGHT = 0x2000
PAD_DOWN = 0x4000
PAD_LEFT = 0x8000
PAD_CIRCLE = 0x20
PAD_CROSS = 0x40
PAD_SQUARE = 0x80
PAD_TRIANGLE = 0x10

AFFECTION_SCALE = 0x800B3FD0
AFFECTION_MASK = 0x800B3FE0
AFFECTION_MODE = 0x800B3FF0
AFFECTION_MODS = 0x800B4000
AFFECTION_STEPS = 0x800B4068
FRIEND_SCALE = 0x800B4070
MODE_OFFSETS = {
    1: (50, 35, 20, 20, 5, 5, 0),
    2: (0, 0, 0, 0, 0, 0, 0),
    3: (50, 50, 50, 20, 20, 20, 20),
    4: (10, 10, 10, 10, 0, 0, 0),
    5: (20, 20, 20, 20, 0, -5, 0),
    6: (0, 0, 0, 0, -5, -5, -5),
}

GIRL_NAMES = 0x800B34C4
SHIORI_CALL = 0x800AFA4C
YUMI_SUFFIX = 0x800AFA54
GIRL_SUFFIX = 0x800AFA5C
HONORIFICS = (0x800B3504, 0x800B3508)
# `0x80051538`: (close form, usual form) for each girl.
PLAYER_CALLS = {
    0: (("nickname", None), ("given_name", 0)),
    1: (("surname", 0), ("surname", 1)),
    2: (("given_name", 0), ("surname", 0)),
    3: (("nickname", None), ("surname", 0)),
    4: (("given_name", 0), ("surname", 0)),
    5: (("given_name", 1), ("surname", 1)),
    6: (("nickname", None), ("surname", 0)),
    7: (("given_name", 0), ("surname", 0)),
    8: (("nickname", None), ("given_name", 0)),
    9: (("surname", 0), ("surname", 1)),
    10: (("given_name", 1), ("surname", 1)),
    11: (("given_name", 0), ("given_name", 0)),
    12: (("surname", 0), ("surname", 0)),
    13: (("given_name", None), ("given_name", None)),
}


class FestivalError(Exception):
    pass


class Blob:
    """A dump file addressed by its RAM load address."""

    def __init__(self, data: bytes, base: int, path: str = ""):
        self.data = data
        self.base = base
        self.path = path
        self.source = path.removeprefix("/CDROM/").removeprefix("CDROM/")

    def at(self, address: int, size: int = 1) -> int:
        offset = address - self.base
        if offset < 0 or offset + size > len(self.data):
            raise FestivalError(f"{address:#x} is outside {self.path or 'dump data'}")
        return offset

    def _read(self, fmt: str, address: int, count: int = 1) -> tuple:
        size = struct.calcsize(fmt)
        return struct.unpack_from(f"<{count}{fmt}", self.data, self.at(address, size * count))

    def u8(self, address: int) -> int:
        return self.data[self.at(address)]

    def s8(self, address: int) -> int:
        return self._read("b", address)[0]

    def u16(self, address: int) -> int:
        return self._read("H", address)[0]

    def s16(self, address: int) -> int:
        return self._read("h", address)[0]

    def u32(self, address: int) -> int:
        return self._read("I", address)[0]

    def s32(self, address: int) -> int:
        return self._read("i", address)[0]

    def table(self, fmt: str, address: int, count: int) -> list[int]:
        return list(self._read(fmt, address, count))

    def raw(self, address: int) -> bytes:
        return strings.read_cstring(self.data, self.at(address))

    def text(self, address: int) -> str:
        return self.raw(address).decode("cp932", "replace")


def load_overlay(image: disc.DiscImage, name: str) -> Blob:
    path = f"/CDROM/EXEDIR/{name}.EXN"
    data = image.read_file(path)
    if len(data) != OVERLAY_SIZE:
        raise FestivalError(f"unexpected {name}.EXN size: {len(data)}")
    return Blob(data, OVERLAY_BASE, path)


def load_exe(image: disc.DiscImage) -> Blob:
    data = image.read_file("PSX.EXE")
    return Blob(data[0x800:], EXE_BASE, "PSX.EXE")


def resolve(blob: Blob, address: int, dictionary: dict[str, dict], names: dict | None = None) -> dict:
    """Resolve one dump string through the dictionary, with Japanese fallback."""
    offset = blob.at(address)
    raw = strings.read_cstring(blob.data, offset)
    sid = strings.string_id(blob.source, offset, raw)
    source_sha256 = serifu.sha256_hex(raw)
    entry = dictionary.get(sid) or {}
    recorded = entry.get("source_sha256")
    if recorded and recorded != source_sha256:
        raise strings.StringError(f"dictionary entry {sid} is stale for this dump")
    english = str(entry.get("english", "")).strip()
    names = names or {}
    if english:
        text = english
        for key, value in names.items():
            text = text.replace("{" + key + "}", value)
    else:
        text = decode_line(raw, names)
    return {
        "id": sid,
        "path": blob.source,
        "offset": f"0x{offset:06x}",
        "language": "en" if english else "ja",
        "fallback": not english,
        "text": text,
        "source_sha256": source_sha256,
        "raw_has_choice": CHOICE_BREAK in raw,
    }


def decode_line(raw: bytes, names: dict) -> str:
    if raw.endswith(b"nn"):
        raw = raw[:-2]
    out: list[str] = []
    index = 0
    while index < len(raw):
        byte = raw[index]
        if strings.SJIS_LEAD(byte) and index + 1 < len(raw):
            out.append(raw[index : index + 2].decode("cp932", "replace"))
            index += 2
            continue
        char = chr(byte)
        if byte == CHOICE_BREAK:
            out.append(" / ")
        elif char in names:
            out.append(names[char])
        else:
            out.append(char)
        index += 1
    return "".join(out).strip()


class Bank:
    """A dialogue bank: groups of (kind, line)."""

    def __init__(self, image: disc.DiscImage, path: str, groups: int, kinds: int, base: int = BANK_BASE):
        self.blob = Blob(image.read_file(path), base, path)
        self.groups = groups
        self.kinds = kinds

    def entries(self, group: int) -> list[tuple[int, int]]:
        lines = self.blob.u32(self.groups + group * 4)
        kinds = self.blob.u32(self.kinds + group * 4)
        found = []
        index = 0
        while (kind := self.blob.u8(kinds + index)) != GROUP_END:
            found.append((kind, self.blob.u32(lines + index * 4)))
            index += 1
        return found


class Context:
    """Player, girl, and dump state for one festival minigame run."""

    def __init__(
        self,
        image: disc.DiscImage,
        dictionary: dict[str, dict],
        girls: list[dict] | None = None,
        stats: list[int] | None = None,
        profile: dict | None = None,
        seed: int = 1,
        choice: int | None = None,
        partner: int = 0,
        club_index: int = 0,
        mash_every: int = 8,
    ):
        self.image = image
        self.dictionary = dictionary
        self.girls = [{"field_1c6": 0, **girl} for girl in (girls or taiiku.new_game_girls())]
        self.stats = list(stats or stats_mod.START_STATS)
        self.rng = random.Random(seed)
        self.seed = seed
        self.choice = choice
        self.partner = partner
        self.club_index = club_index
        self.mash_every = mash_every
        self.exe = load_exe(image)
        self.profile = dict(profile) if profile else player.make_profile(
            player.load_tables(image), random.Random(seed)
        )
        self.lines: list[dict] = []
        self.stat_deltas: dict[str, int] = {}
        self.speaker = 0
        self.driver = None
        self.event: int | None = None
        self.picker = None

    def pick(self, options: list[int], labels: list[str]) -> int:
        """Choose one option from `--choice`, the host window, or the first entry."""
        if not options:
            raise FestivalError("there is nothing to choose")
        if self.choice is not None:
            if self.choice not in options:
                raise FestivalError(f"--choice must be one of {', '.join(map(str, options))}")
            return self.choice
        if self.picker is not None:
            chosen = self.picker(self, options, labels)
            if chosen in options:
                return chosen
        return options[0]

    def rand(self) -> int:
        return self.rng.randrange(0x8000)

    def stat(self, name: str) -> int:
        return self.stats[stats_mod.STAT_NAMES.index(name)]

    def add_stat(self, name: str, delta: int) -> None:
        index = stats_mod.STAT_NAMES.index(name)
        before = self.stats[index]
        self.stats[index] = max(0, min(stats_mod.STAT_MAX, before + delta))
        self.stat_deltas[name] = self.stat_deltas.get(name, 0) + self.stats[index] - before

    def eligible(self, girl: int) -> bool:
        return bool(self.girls[girl].get("eligible"))

    def friendship(self, girl: int) -> int:
        index = girl % 13
        value = stats_mod.towards_zero_div(
            self.girls[index]["field_1c2"] * self.exe.u8(FRIEND_SCALE + index), 100
        )
        return max(0, min(100, value))

    def affection(self, girl: int) -> int:
        index = girl % 13
        value = stats_mod.towards_zero_div(
            self.girls[index]["field_1be"] * self.exe.u8(AFFECTION_SCALE + index), 100
        )
        mask = self.exe.u8(AFFECTION_MASK + index)
        offsets = MODE_OFFSETS.get(self.exe.u8(AFFECTION_MODE + index))
        steps = self.exe.table("B", AFFECTION_STEPS, 7)
        mods = self.exe.table("b", AFFECTION_MODS + index * 8, 8)
        if offsets:
            for bit in range(6):
                if not mask & (1 << (bit + 1)):
                    continue
                stat = self.stats[bit + 1] & 0xFFFFFFFF
                tier = next(
                    (i for i in range(7) if ((steps[i] + offsets[i]) & 0xFFFFFFFF) < stat), 7
                )
                value += mods[tier]
        return max(0, min(100, value))

    def relation_raw(self, girl: int) -> int:
        friend = self.friendship(girl)
        if friend < 10:
            return 4
        if friend < 30:
            return 3
        love = self.affection(girl)
        if friend < 50:
            return 3 if love < 50 else 1
        if friend < 80:
            return 2 if love < 50 else 1
        return 0x82 if love < 50 else 0x80

    def relation(self, girl: int) -> int:
        return self.relation_raw(girl) & 0x7F

    def girl_surname(self, girl: int) -> str:
        return self.exe.text(self.exe.u32(GIRL_NAMES + (girl & 0xF) * 4))

    def girl_call(self, girl: int) -> str:
        if girl == 0:
            return self.exe.text(SHIORI_CALL)
        if girl == 10:
            return self.exe.text(self.exe.u32(GIRL_NAMES + 15 * 4)) + self.exe.text(YUMI_SUFFIX)
        if girl == 12:
            return self.girl_surname(12)
        return self.girl_surname(girl) + self.exe.text(GIRL_SUFFIX)

    def player_call(self, girl: int) -> str:
        forms = PLAYER_CALLS.get(girl, (("surname", 0), ("surname", 0)))
        field, honorific = forms[0] if self.relation_raw(girl) & 0x80 else forms[1]
        name = self.profile[field]
        if honorific is not None:
            name += self.exe.text(HONORIFICS[honorific])
        return name

    def names(self, girl: int | None = None) -> dict:
        girl = self.speaker if girl is None else girl
        surname, given = self.profile["surname"], self.profile["given_name"]
        return {
            "P": self.player_call(girl),
            "G": self.girl_call(girl),
            "p": surname,
            "m": given,
            "F": surname + given,
        }

    def say(self, bank: Bank, group: int) -> None:
        names = self.names()
        for kind, address in bank.entries(group):
            line = resolve(bank.blob, address, self.dictionary, names)
            line["kind"] = kind
            line["group"] = group
            self.lines.append(line)

    def label(self, blob: Blob, address: int) -> dict:
        line = resolve(blob, address, self.dictionary)
        self.lines.append(line)
        return line

    def result(self, **summary) -> dict:
        return {
            "finished": True,
            "summary": summary,
            "lines": self.lines,
            "girls": self.girls,
            "stat_deltas": self.stat_deltas,
        }


FRAME_LIMIT = 60 * 60 * 20


def run(ctx: Context, game) -> dict:
    """Play a frame-stepped minigame through the host driver or its autopilot."""
    if ctx.driver is not None:
        ctx.driver(ctx, game)
    else:
        frames = 0
        while not game.finished:
            game.tick(game.autopilot())
            frames += 1
            if frames > FRAME_LIMIT:
                raise FestivalError(f"{game.title} did not finish")
    result = game.result()
    result["finished"] = bool(game.finished)
    return result
