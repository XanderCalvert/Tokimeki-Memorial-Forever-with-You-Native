"""Resolve dialogue units from a dump's SERIFU banks.

Unit IDs match the sibling research catalogue: the first 16 hex digits of
SHA-256 over `SERIFU/<file>|<start>|` plus the unit's raw bytes. Japanese
text is decoded from the dump. Control bytes stay in locked segments.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import disc

SJIS_LEAD = lambda b: (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xFC)
SJIS_TRAIL = lambda b: (0x40 <= b <= 0x7E) or (0x80 <= b <= 0xFC)
SERIFU_PREFIX = "/CDROM/SERIFU/"


class ScriptError(Exception):
    pass


@dataclass
class Token:
    kind: str
    offset: int
    length: int
    raw: bytes
    text: str | None = None


@dataclass
class Segment:
    type: str
    offset: int
    raw: bytes
    text: str = ""

    @property
    def hex(self) -> str:
        return self.raw.hex()


@dataclass
class Unit:
    id: str
    source_file: str
    disc_path: str
    start: int
    end: int
    raw: bytes
    japanese: str
    segments: list[Segment] = field(default_factory=list)

    @property
    def template(self) -> str:
        parts = []
        for segment in self.segments:
            if segment.type == "text":
                parts.append(segment.text)
            elif segment.type == "text_suspect":
                parts.append(f"[SUSPECT_{segment.hex.upper()}]")
            else:
                parts.append(f"[CTRL_{segment.hex.upper()}]")
        return "".join(parts)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unit_id(source_file: str, start: int, raw: bytes) -> str:
    payload = f"{source_file}|{start}|".encode("utf-8") + raw
    return hashlib.sha256(payload).hexdigest()[:16]


def tokenize(data: bytes) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    n = len(data)
    while i < n:
        b = data[i]
        if b == 0x00:
            j = i
            while j < n and data[j] == 0x00:
                j += 1
            tokens.append(Token("zero_run", i, j - i, data[i:j]))
            i = j
            continue
        if SJIS_LEAD(b) and i + 1 < n:
            trail = data[i + 1]
            pair = data[i : i + 2]
            text = pair.decode("shift_jis", errors="replace")
            kind = "sjis" if SJIS_TRAIL(trail) else "sjis_suspect"
            tokens.append(Token(kind, i, 2, pair, text=text))
            i += 2
            continue
        if 0x20 <= b <= 0x7E:
            tokens.append(Token("ascii", i, 1, data[i : i + 1], text=chr(b)))
            i += 1
            continue
        tokens.append(Token("raw", i, 1, data[i : i + 1]))
        i += 1
    return tokens


def _segment_kind(token: Token) -> str:
    if token.kind == "sjis":
        return "text"
    if token.kind == "sjis_suspect":
        return "text_suspect"
    return "control"


def _build_segment(kind: str, tokens: list[Token]) -> Segment:
    raw = b"".join(token.raw for token in tokens)
    text = "".join(token.text or "" for token in tokens) if kind != "control" else ""
    return Segment(type=kind, offset=tokens[0].offset, raw=raw, text=text)


def build_units(data: bytes, source_file: str, disc_path: str) -> list[Unit]:
    tokens = tokenize(data)
    units: list[Unit] = []
    current: list[Token] = []

    def flush() -> None:
        if not current:
            return
        start = current[0].offset
        end = current[-1].offset + current[-1].length
        raw = data[start:end]
        segments: list[Segment] = []
        kind = None
        group: list[Token] = []
        for token in current:
            next_kind = _segment_kind(token)
            if next_kind != kind:
                if group:
                    segments.append(_build_segment(kind, group))
                group = []
                kind = next_kind
            group.append(token)
        if group:
            segments.append(_build_segment(kind, group))
        japanese = "".join(segment.text for segment in segments if segment.type == "text")
        units.append(
            Unit(
                id=unit_id(source_file, start, raw),
                source_file=source_file,
                disc_path=disc_path,
                start=start,
                end=end,
                raw=raw,
                japanese=japanese,
                segments=segments,
            )
        )

    for token in tokens:
        if token.kind == "zero_run":
            flush()
            current = []
        else:
            current.append(token)
    flush()
    return units


def source_file_for(disc_path: str) -> str:
    path = disc.normalize_path(disc_path)
    if path.startswith("/CDROM/"):
        return path[len("/CDROM/") :]
    return path.lstrip("/")


def serifu_entries(image: disc.DiscImage) -> list[disc.DirEntry]:
    entries = [
        entry
        for entry in disc.flatten(image.root)
        if entry.path.startswith(SERIFU_PREFIX) and entry.path.endswith(".BIN")
    ]
    entries.sort(key=lambda entry: entry.path)
    return entries


def load_units(image: disc.DiscImage) -> list[Unit]:
    units: list[Unit] = []
    for entry in serifu_entries(image):
        data = image.read_file(entry.path)
        units.extend(build_units(data, source_file_for(entry.path), entry.path))
    return units


def find_unit(units: list[Unit], wanted_id: str) -> Unit:
    matches = [unit for unit in units if unit.id == wanted_id.lower()]
    if not matches:
        raise ScriptError(f"unit not found: {wanted_id}")
    if len(matches) > 1:
        raise ScriptError(f"unit id is not unique: {wanted_id}")
    return matches[0]


def load_dictionary(folder: Path) -> dict[str, dict]:
    entries: dict[str, dict] = {}
    if not folder.is_dir():
        return entries
    for path in sorted(folder.glob("*.json")):
        with path.open(encoding="utf-8") as handle:
            payload = json.load(handle)
        if not isinstance(payload, dict):
            continue
        for key, value in payload.items():
            if isinstance(value, dict):
                entries[str(value.get("id", key))] = value
    return entries


def dictionary_text(unit: Unit, entry: dict | None) -> str | None:
    if not entry:
        return None
    segments = entry.get("segments")
    if not isinstance(segments, list):
        return None
    texts = []
    saw_english = False
    for item in segments:
        if not isinstance(item, dict) or item.get("type") != "text":
            continue
        english = str(item.get("english", ""))
        if english:
            saw_english = True
        texts.append(english)
    if not saw_english:
        return None
    return "".join(texts)


def resolve_unit(unit: Unit, dictionary: dict[str, dict] | None = None) -> dict:
    dictionary = dictionary or {}
    translated = dictionary_text(unit, dictionary.get(unit.id))
    fallback = translated is None
    return {
        "id": unit.id,
        "source_file": unit.source_file,
        "disc_path": unit.disc_path,
        "offset": f"0x{unit.start:06x}",
        "language": "ja" if fallback else "en",
        "fallback": fallback,
        "japanese": unit.japanese,
        "text": unit.japanese if fallback else translated,
        "template": unit.template,
        "segments": [
            {
                "type": segment.type,
                "offset": segment.offset,
                "hex": segment.hex,
                "text": segment.text,
                "locked": segment.type != "text",
            }
            for segment in unit.segments
        ],
    }
