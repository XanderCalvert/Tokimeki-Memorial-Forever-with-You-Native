"""Decode Sony TIM images from a player dump.

Confirmed on the local Rev 4 dump: `CDROM/FUKUTEST/EFONT162.TIM` is a
4bpp TIM with a CLUT. Pixel width is stored in 16-bit VRAM units.
"""
from __future__ import annotations

import struct

TIM_MAGIC = 0x10


class TimError(Exception):
    pass


def parse_tim(data: bytes, offset: int = 0) -> dict:
    if offset + 8 > len(data):
        raise TimError("TIM header is truncated")
    magic, flag = struct.unpack_from("<II", data, offset)
    if magic != TIM_MAGIC:
        raise TimError("missing TIM magic")
    pmode = flag & 0x3
    has_clut = bool(flag & 0x8)
    pos = offset + 8
    clut = None
    if has_clut:
        if pos + 12 > len(data):
            raise TimError("TIM CLUT header is truncated")
        size, x, y, width, height = struct.unpack_from("<IHHHH", data, pos)
        start = pos + 12
        end = pos + size
        if end > len(data) or start > end:
            raise TimError("TIM CLUT data is truncated")
        clut = {
            "x": x,
            "y": y,
            "width": width,
            "height": height,
            "entries": [
                struct.unpack_from("<H", data, start + index * 2)[0]
                for index in range(width * height)
            ],
        }
        pos = end
    if pos + 12 > len(data):
        raise TimError("TIM image header is truncated")
    size, x, y, width_units, height = struct.unpack_from("<IHHHH", data, pos)
    start = pos + 12
    end = pos + size
    if end > len(data) or start > end:
        raise TimError("TIM image data is truncated")
    pixels = data[start:end]
    if pmode == 0:
        width = width_units * 4
    elif pmode == 1:
        width = width_units * 2
    elif pmode == 2:
        width = width_units
    elif pmode == 3:
        width = (width_units * 2) // 3
    else:
        raise TimError(f"unsupported TIM pixel mode {pmode}")
    return {
        "flag": flag,
        "pmode": pmode,
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "width_units": width_units,
        "clut": clut,
        "pixels": pixels,
    }


def _rgb555(entry: int) -> tuple[int, int, int]:
    red = (entry & 0x1F) << 3
    green = ((entry >> 5) & 0x1F) << 3
    blue = ((entry >> 10) & 0x1F) << 3
    return red, green, blue


def decode_rgb(data: bytes, offset: int = 0) -> dict:
    tim = parse_tim(data, offset)
    width = tim["width"]
    height = tim["height"]
    rgb = bytearray(width * height * 3)
    pixels = tim["pixels"]
    if tim["pmode"] in (0, 1):
        if not tim["clut"]:
            raise TimError("indexed TIM has no CLUT")
        palette = [_rgb555(entry) for entry in tim["clut"]["entries"]]
        if tim["pmode"] == 0:
            needed = (width * height + 1) // 2
            if len(pixels) < needed:
                raise TimError("4bpp TIM pixel data is truncated")
            for index in range(width * height):
                packed = pixels[index // 2]
                colour = packed & 0x0F if index % 2 == 0 else packed >> 4
                rgb[index * 3 : index * 3 + 3] = bytes(palette[colour])
        else:
            if len(pixels) < width * height:
                raise TimError("8bpp TIM pixel data is truncated")
            for index in range(width * height):
                rgb[index * 3 : index * 3 + 3] = bytes(palette[pixels[index]])
    elif tim["pmode"] == 2:
        if len(pixels) < width * height * 2:
            raise TimError("16bpp TIM pixel data is truncated")
        for index in range(width * height):
            entry = struct.unpack_from("<H", pixels, index * 2)[0]
            rgb[index * 3 : index * 3 + 3] = bytes(_rgb555(entry))
    else:
        raise TimError("24bpp TIM decode is not needed for the Rev 4 proof")
    return {
        "width": width,
        "height": height,
        "pmode": tim["pmode"],
        "rgb": bytes(rgb),
    }
