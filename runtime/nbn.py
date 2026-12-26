"""Decode Rev 4 NBN tile sheets from a player dump.

Confirmed on the local Rev 4 dump: `FUKUTEST/MAINROM.NBN` and
`FUKUTEST/EXAMINE.NBN` are raw 4bpp sheets, 128 pixels wide, low nibble
first. Palettes live in `PSX.EXE`, not in the NBN file.
"""
from __future__ import annotations

NBN_WIDTH = 128


class NbnError(Exception):
    pass


def rgb555(entry: int) -> tuple[int, int, int]:
    return ((entry & 31) << 3, ((entry >> 5) & 31) << 3, ((entry >> 10) & 31) << 3)


def decode_4bpp(
    data: bytes,
    palette: list[tuple[int, int, int]],
    width: int = NBN_WIDTH,
) -> dict:
    if width < 2 or width % 2:
        raise NbnError("NBN width must be a positive even pixel count")
    if len(palette) < 16:
        raise NbnError("4bpp NBN needs a 16-colour palette")
    pixels = len(data) * 2
    if pixels % width:
        raise NbnError("NBN byte length does not fill a 4bpp sheet")
    height = pixels // width
    indices = bytearray(pixels)
    rgb = bytearray(pixels * 3)
    for index in range(pixels):
        packed = data[index // 2]
        colour = packed & 0x0F if index % 2 == 0 else packed >> 4
        indices[index] = colour
        rgb[index * 3 : index * 3 + 3] = bytes(palette[colour])
    return {
        "width": width,
        "height": height,
        "indices": bytes(indices),
        "rgb": bytes(rgb),
        "palette": list(palette),
    }
