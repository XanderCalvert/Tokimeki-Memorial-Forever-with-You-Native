"""Look up dump strings that are not SERIFU dialogue units.

IDs use the same hash shape as dialogue units: the first 16 hex digits of
SHA-256 over `path|offset|` plus the raw bytes. Japanese comes from the
dump. The dictionary supplies English when an entry exists.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import serifu

NAME_OPCODE = 0x50
LINE_BREAK = 0x20
SJIS_LEAD = lambda b: (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xFC)
SJIS_TRAIL = lambda b: (0x40 <= b <= 0x7E) or (0x80 <= b <= 0xFC)


class StringError(Exception):
    pass


def string_id(path: str, offset: int, raw: bytes) -> str:
    payload = f"{path}|{offset}|".encode("utf-8") + raw
    return hashlib.sha256(payload).hexdigest()[:16]


def read_cstring(data: bytes, offset: int) -> bytes:
    if offset < 0 or offset >= len(data):
        raise StringError(f"string offset out of range: {offset:#x}")
    end = data.find(b"\x00", offset)
    if end < 0:
        raise StringError(f"unterminated string at {offset:#x}")
    return data[offset:end]


def decode_sjis_run(raw: bytes) -> str:
    return raw.decode("shift_jis")


def tokenize_overlay(raw: bytes) -> list[dict]:
    tokens: list[dict] = []
    i = 0
    text = bytearray()

    def flush() -> None:
        if text:
            tokens.append({"op": "text", "text": decode_sjis_run(bytes(text))})
            text.clear()

    while i < len(raw):
        byte = raw[i]
        if SJIS_LEAD(byte) and i + 1 < len(raw) and SJIS_TRAIL(raw[i + 1]):
            text.extend(raw[i : i + 2])
            i += 2
            continue
        if byte == NAME_OPCODE:
            flush()
            tokens.append({"op": "name"})
            i += 1
            continue
        if byte == LINE_BREAK:
            flush()
            tokens.append({"op": "break"})
            i += 1
            continue
        text.append(byte)
        i += 1
    flush()
    return tokens


def apply_name(tokens: list[dict], full_name: str) -> list[dict]:
    applied = []
    for token in tokens:
        if token["op"] == "name":
            applied.append({"op": "text", "text": full_name})
        else:
            applied.append(token)
    return applied


def tokens_to_lines(tokens: list[dict]) -> list[str]:
    lines = [""]
    for token in tokens:
        if token["op"] == "text":
            lines[-1] += token["text"]
        elif token["op"] == "break":
            lines.append("")
    return [line for line in lines if line]


def resolve_string(
    path: str,
    offset: int,
    raw: bytes,
    dictionary: dict[str, dict],
    ja_name: str = "",
    en_name: str = "",
) -> dict:
    sid = string_id(path, offset, raw)
    source_sha256 = serifu.sha256_hex(raw)
    entry = dictionary.get(sid) or {}
    recorded = entry.get("source_sha256")
    if recorded and recorded != source_sha256:
        raise StringError(f"dictionary entry {sid} is stale for this dump")
    english = str(entry.get("english", "")).strip()
    fallback = not english
    if fallback:
        lines = tokens_to_lines(apply_name(tokenize_overlay(raw), ja_name))
        language = "ja"
        text = "\n".join(lines)
    else:
        text = english.replace("{name}", en_name)
        lines = [part for part in text.splitlines() if part]
        language = "en"
    return {
        "id": sid,
        "path": path,
        "offset": f"0x{offset:06x}",
        "language": language,
        "fallback": fallback,
        "text": text,
        "lines": lines,
        "source_sha256": source_sha256,
    }
