"""Player-facing script ops from a resolved dialogue unit.

Looks up text by unit ID, keeps locked controls, and expands the Rev 4
name opcode. Pointer prefixes stay in the unit and are not drawn.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import serifu

NAME_OPCODE = "50"
LINE_BREAK = "20"
CHOICE_BREAK = "71"


def payload_start(unit: serifu.Unit) -> int:
    return unit.start + serifu.leading_pointer_bytes(unit.raw)


def player_ops(unit: serifu.Unit, resolved: dict) -> list[dict]:
    start = payload_start(unit)
    ops: list[dict] = []
    for segment in resolved["segments"]:
        if int(segment["offset"]) < start:
            continue
        if segment["type"] == "text":
            if segment["text"]:
                ops.append({"op": "text", "text": segment["text"]})
            continue
        if segment["type"] != "control":
            continue
        code = segment["hex"]
        if code == NAME_OPCODE:
            ops.append({"op": "name", "hex": code})
        elif code == LINE_BREAK:
            ops.append({"op": "break", "hex": code})
        elif code == CHOICE_BREAK:
            ops.append({"op": "choice", "hex": code})
        else:
            ops.append({"op": "control", "hex": code})
    return ops


def inserted_name(given_name: str, language: str) -> str:
    given_name = given_name.strip() or "Player"
    if language == "ja":
        return f"{given_name}君"
    return given_name


def apply_names(ops: list[dict], given_name: str, language: str) -> list[dict]:
    name = inserted_name(given_name, language)
    applied = []
    for op in ops:
        if op["op"] == "name":
            applied.append({"op": "text", "text": name, "inserted": True})
        else:
            applied.append(op)
    return applied


def spoken_lines(ops: list[dict]) -> list[str]:
    lines = [""]
    for op in ops:
        if op["op"] == "text":
            lines[-1] += op["text"]
        elif op["op"] == "break":
            lines.append("")
        elif op["op"] == "choice":
            lines.append("")
    return [line for line in lines if line]


def choice_options(ops: list[dict]) -> list[str] | None:
    if not any(op["op"] == "choice" for op in ops):
        return None
    options = [""]
    for op in ops:
        if op["op"] == "choice":
            options.append("")
        elif op["op"] == "text":
            options[-1] += op["text"]
        elif op["op"] == "break":
            options[-1] += " "
    return [option.strip() for option in options if option.strip()]


def resolve_player_unit(
    unit: serifu.Unit,
    dictionary: dict[str, dict],
    following: serifu.Unit | None,
    given_name: str,
) -> dict:
    resolved = serifu.resolve_unit(unit, dictionary, following)
    ops = apply_names(
        player_ops(unit, resolved), given_name, resolved["language"]
    )
    lines = spoken_lines(ops)
    choices = choice_options(ops)
    return {
        **resolved,
        "ops": ops,
        "lines": lines,
        "choices": choices,
        "player_text": " ".join(lines),
        "controls": [
            segment["hex"]
            for segment in resolved["segments"]
            if segment["locked"]
        ],
    }
