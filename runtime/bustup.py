"""Decode Rev 4 BUSTUP portrait sheets from a player dump.

Confirmed on the local Rev 4 dump: `BUSTUP/*.BIN` files are 92160-byte
8bpp sheets. The header sprite size is 64x80. The CLUT starts at file
offset 0xAC with 64 RGB555 entries. Index 0 is transparent. Pixels start
at offset 0x280. The sheet is 128 pixels wide.
"""
from __future__ import annotations

import struct

from nbn import rgb555

BUSTUP_SIZE = 92160
PALETTE_OFFSET = 0xAC
PIXEL_OFFSET = 0x280
SHEET_WIDTH = 128
PALETTE_COUNT = 64


class BustupError(Exception):
    pass


def parse_header(data: bytes) -> dict:
    if len(data) < PIXEL_OFFSET:
        raise BustupError("BUSTUP file is shorter than its header")
    kind, sprite_width, sprite_height = struct.unpack_from("<HHH", data, 0)
    if kind != 6:
        raise BustupError(f"unsupported BUSTUP type {kind}")
    return {
        "type": kind,
        "sprite_width": sprite_width,
        "sprite_height": sprite_height,
    }


def decode(data: bytes) -> dict:
    header = parse_header(data)
    if len(data) < BUSTUP_SIZE:
        raise BustupError("BUSTUP file is truncated")
    palette = [
        rgb555(struct.unpack_from("<H", data, PALETTE_OFFSET + index * 2)[0])
        for index in range(PALETTE_COUNT)
    ]
    pixels = data[PIXEL_OFFSET:]
    height = len(pixels) // SHEET_WIDTH
    if height < 1:
        raise BustupError("BUSTUP sheet has no pixel rows")
    used = SHEET_WIDTH * height
    indices = pixels[:used]
    rgb = bytearray(used * 3)
    for index, colour in enumerate(indices):
        rgb[index * 3 : index * 3 + 3] = bytes(palette[colour] if colour < PALETTE_COUNT else (0, 0, 0))
    return {
        "width": SHEET_WIDTH,
        "height": height,
        "sprite_width": header["sprite_width"],
        "sprite_height": header["sprite_height"],
        "indices": bytes(indices),
        "rgb": bytes(rgb),
        "palette": palette,
    }


def crop(
    sheet: dict,
    left: int,
    top: int,
    right: int,
    bottom: int,
) -> dict:
    width = right - left
    height = bottom - top
    if width < 1 or height < 1:
        raise BustupError("BUSTUP crop is empty")
    rgb = bytearray(width * height * 3)
    indices = bytearray(width * height)
    for y in range(height):
        src_y = top + y
        if src_y < 0 or src_y >= sheet["height"]:
            continue
        for x in range(width):
            src_x = left + x
            if src_x < 0 or src_x >= sheet["width"]:
                continue
            src = src_y * sheet["width"] + src_x
            dest = y * width + x
            indices[dest] = sheet["indices"][src]
            rgb[dest * 3 : dest * 3 + 3] = sheet["rgb"][src * 3 : src * 3 + 3]
    return {
        "width": width,
        "height": height,
        "indices": bytes(indices),
        "rgb": bytes(rgb),
    }
