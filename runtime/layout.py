"""Wrap and page UTF-8 text for the PC text box.

PlayStation line widths and line counts are not used. A script line break
stays a break. Extra length wraps, then pages when the box is full.
"""
from __future__ import annotations


def wrap_line(text: str, width: int) -> list[str]:
    if width < 1:
        raise ValueError("wrap width must be at least 1")
    if text == "":
        return [""]
    if " " not in text:
        return [text[i : i + width] for i in range(0, len(text), width)]
    rows: list[str] = []
    current = ""
    for word in text.split():
        chunks = (
            [word]
            if len(word) <= width
            else [word[i : i + width] for i in range(0, len(word), width)]
        )
        for chunk in chunks:
            candidate = chunk if not current else f"{current} {chunk}"
            if len(candidate) <= width:
                current = candidate
            else:
                if current:
                    rows.append(current)
                current = chunk
    if current:
        rows.append(current)
    return rows or [""]


def wrap_lines(lines: list[str], width: int) -> list[str]:
    wrapped: list[str] = []
    for line in lines:
        wrapped.extend(wrap_line(line, width))
    return wrapped


def paginate(rows: list[str], height: int) -> list[list[str]]:
    if height < 1:
        raise ValueError("page height must be at least 1")
    if not rows:
        return [[]]
    return [rows[i : i + height] for i in range(0, len(rows), height)]


def layout_lines(lines: list[str], width: int, height: int) -> list[list[str]]:
    return paginate(wrap_lines(lines, width), height)
