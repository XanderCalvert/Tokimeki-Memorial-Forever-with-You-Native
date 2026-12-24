"""Decode PlayStation BS still images from a player dump.

Confirmed on the local Rev 4 dump: `.BS` files start with the MDEC
header magic `0x3800`. Width and height are not stored in the file, so
the decoder counts macroblocks and picks a matching frame size.
"""
from __future__ import annotations

import math
import struct

BS_MAGIC = 0x3800
END_OF_FRAME = 0x1FF

# MPEG-1 / PSX AC codes without the sign bit.
AC_CODES = (
    ("11", 0, 1),
    ("011", 1, 1),
    ("0100", 0, 2),
    ("0101", 2, 1),
    ("00101", 0, 3),
    ("00111", 3, 1),
    ("00110", 4, 1),
    ("000110", 1, 2),
    ("000111", 5, 1),
    ("000101", 6, 1),
    ("000100", 7, 1),
    ("0000110", 0, 4),
    ("0000100", 2, 2),
    ("0000111", 8, 1),
    ("0000101", 9, 1),
    ("00100110", 0, 5),
    ("00100001", 0, 6),
    ("00100101", 1, 3),
    ("00100100", 3, 2),
    ("00100111", 10, 1),
    ("00100011", 11, 1),
    ("00100010", 12, 1),
    ("00100000", 13, 1),
    ("0000001010", 0, 7),
    ("0000001100", 1, 4),
    ("0000001011", 2, 3),
    ("0000001111", 4, 2),
    ("0000001001", 5, 2),
    ("0000001110", 14, 1),
    ("0000001101", 15, 1),
    ("0000001000", 16, 1),
    ("000000011101", 0, 8),
    ("000000011000", 0, 9),
    ("000000010011", 0, 10),
    ("000000010000", 0, 11),
    ("000000011011", 1, 5),
    ("000000010100", 2, 4),
    ("000000011100", 3, 3),
    ("000000010010", 4, 3),
    ("000000011110", 6, 2),
    ("000000010101", 7, 2),
    ("000000010001", 8, 2),
    ("000000011111", 17, 1),
    ("000000011010", 18, 1),
    ("000000011001", 19, 1),
    ("000000010111", 20, 1),
    ("000000010110", 21, 1),
    ("0000000011010", 0, 12),
    ("0000000011001", 0, 13),
    ("0000000011000", 0, 14),
    ("0000000010111", 0, 15),
    ("0000000010110", 1, 6),
    ("0000000010101", 1, 7),
    ("0000000010100", 2, 5),
    ("0000000010011", 3, 4),
    ("0000000010010", 5, 3),
    ("0000000010001", 9, 2),
    ("0000000010000", 10, 2),
    ("0000000011111", 22, 1),
    ("0000000011110", 23, 1),
    ("0000000011101", 24, 1),
    ("0000000011100", 25, 1),
    ("0000000011011", 26, 1),
    ("00000000011111", 0, 16),
    ("00000000011110", 0, 17),
    ("00000000011101", 0, 18),
    ("00000000011100", 0, 19),
    ("00000000011011", 0, 20),
    ("00000000011010", 0, 21),
    ("00000000011001", 0, 22),
    ("00000000011000", 0, 23),
    ("00000000010111", 0, 24),
    ("00000000010110", 0, 25),
    ("00000000010101", 0, 26),
    ("00000000010100", 0, 27),
    ("00000000010011", 0, 28),
    ("00000000010010", 0, 29),
    ("00000000010001", 0, 30),
    ("00000000010000", 0, 31),
    ("000000000011000", 0, 32),
    ("000000000010111", 0, 33),
    ("000000000010110", 0, 34),
    ("000000000010101", 0, 35),
    ("000000000010100", 0, 36),
    ("000000000010011", 0, 37),
    ("000000000010010", 0, 38),
    ("000000000010001", 0, 39),
    ("000000000010000", 0, 40),
    ("000000000011111", 1, 8),
    ("000000000011110", 1, 9),
    ("000000000011101", 1, 10),
    ("000000000011100", 1, 11),
    ("000000000011011", 1, 12),
    ("000000000011010", 1, 13),
    ("000000000011001", 1, 14),
    ("0000000000010011", 1, 15),
    ("0000000000010010", 1, 16),
    ("0000000000010001", 1, 17),
    ("0000000000010000", 1, 18),
    ("0000000000010100", 6, 3),
    ("0000000000011010", 11, 2),
    ("0000000000011001", 12, 2),
    ("0000000000011000", 13, 2),
    ("0000000000010111", 14, 2),
    ("0000000000010110", 15, 2),
    ("0000000000010101", 16, 2),
    ("0000000000011111", 27, 1),
    ("0000000000011110", 28, 1),
    ("0000000000011101", 29, 1),
    ("0000000000011100", 30, 1),
    ("0000000000011011", 31, 1),
)

QUANT = (
    2, 16, 19, 22, 26, 27, 29, 34,
    16, 16, 22, 24, 27, 29, 34, 37,
    19, 22, 26, 27, 29, 34, 34, 38,
    22, 22, 26, 27, 29, 34, 37, 40,
    22, 26, 27, 29, 32, 35, 40, 48,
    26, 27, 29, 32, 35, 40, 48, 58,
    26, 27, 29, 34, 38, 46, 56, 69,
    27, 29, 35, 38, 46, 56, 69, 83,
)
ZIGZAG = (
    0, 1, 8, 16, 9, 2, 3, 10,
    17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34,
    27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36,
    29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46,
    53, 60, 61, 54, 47, 55, 62, 63,
)


class BsError(Exception):
    pass


class BitReader:
    """Read BS bits from 16-bit little-endian words, MSB first."""

    def __init__(self, data: bytes) -> None:
        if len(data) % 2:
            data += b"\x00"
        self.data = data
        self.pos = 0
        self.buf = 0
        self.have = 0

    def _fill(self) -> None:
        while self.have <= 16:
            if self.pos + 1 < len(self.data):
                word = self.data[self.pos] | (self.data[self.pos + 1] << 8)
            elif self.pos < len(self.data):
                word = self.data[self.pos]
            else:
                word = 0
            self.pos += 2
            self.buf = (self.buf << 16) | word
            self.have += 16

    def peek(self, count: int) -> int:
        self._fill()
        return (self.buf >> (self.have - count)) & ((1 << count) - 1)

    def read(self, count: int) -> int:
        value = self.peek(count)
        self.have -= count
        self.buf &= (1 << self.have) - 1 if self.have else 0
        return value


def _build_lut() -> list[tuple[str, int, int, int]]:
    lut = [("none", 0, 0, 0)] * 65536
    def fill(code: str, kind: str, run: int, level: int) -> None:
        length = len(code)
        prefix = int(code, 2)
        span = 1 << (16 - length)
        for extra in range(span):
            lut[(prefix << (16 - length)) | extra] = (kind, length, run, level)
    for code, run, level in AC_CODES:
        fill(code, "ac", run, level)
    fill("10", "eob", 0, 0)
    fill("000001", "esc", 0, 0)
    return lut


AC_LUT = _build_lut()


def signed10(value: int) -> int:
    value &= 0x3FF
    return value - 0x400 if value & 0x200 else value


def parse_header(data: bytes) -> dict:
    if len(data) < 8:
        raise BsError("BS file is shorter than its header")
    rlsize, magic, quant, version = struct.unpack_from("<HHHH", data, 0)
    if magic != BS_MAGIC:
        raise BsError("missing BS magic 0x3800")
    if version not in (1, 2, 3):
        raise BsError(f"unsupported BS version {version}")
    return {
        "rlsize": rlsize,
        "magic": magic,
        "quant": quant,
        "version": version,
    }


def decode_blocks(data: bytes) -> dict:
    header = parse_header(data)
    if header["version"] == 3:
        raise BsError("BS version 3 is not used by these Rev 4 stills")
    reader = BitReader(data[8:])
    blocks: list[list[int]] = []
    while True:
        dc = reader.read(10)
        if dc == END_OF_FRAME:
            break
        coeffs = [0] * 64
        coeffs[0] = signed10(dc)
        index = 0
        while True:
            kind, length, run, level = AC_LUT[reader.peek(16)]
            if kind == "none":
                raise BsError("invalid BS VLC code")
            if kind == "eob":
                reader.read(2)
                break
            if kind == "esc":
                reader.read(6)
                run = reader.read(6)
                level = signed10(reader.read(10))
            else:
                reader.read(length)
                if reader.read(1):
                    level = -level
            index += run + 1
            if index > 63:
                raise BsError("BS run went past the end of a block")
            coeffs[index] = level
        blocks.append(coeffs)
        if len(blocks) > 20000:
            raise BsError("BS frame has too many blocks")
    if not blocks or len(blocks) % 6:
        raise BsError("BS block count is not a whole number of macroblocks")
    header["blocks"] = blocks
    header["macroblocks"] = len(blocks) // 6
    return header


def candidate_sizes(macroblocks: int) -> list[tuple[int, int]]:
    sizes = []
    for height_mb in range(1, macroblocks + 1):
        if macroblocks % height_mb:
            continue
        width_mb = macroblocks // height_mb
        sizes.append((width_mb * 16, height_mb * 16))
    return sizes


def choose_size(macroblocks: int) -> tuple[int, int]:
    preferred = (
        (320, 240),
        (256, 240),
        (320, 224),
        (160, 240),
        (320, 160),
        (160, 160),
        (128, 160),
        (96, 128),
        (80, 96),
    )
    sizes = candidate_sizes(macroblocks)
    for size in preferred:
        if size in sizes:
            return size
    # Prefer a landscape or square frame close to 320x240.
    landscape = [size for size in sizes if size[0] >= size[1]]
    pool = landscape or sizes
    return min(pool, key=lambda size: abs(size[0] - 320) + abs(size[1] - 240))


_IDCT_C = tuple(1 / math.sqrt(2) if i == 0 else 1.0 for i in range(8))
_IDCT_COS = tuple(
    tuple(math.cos((2 * x + 1) * u * math.pi / 16) for u in range(8))
    for x in range(8)
)


def _idct(block: list[int]) -> list[float]:
    tmp = [0.0] * 64
    for y in range(8):
        row = y * 8
        for x in range(8):
            total = 0.0
            for u in range(8):
                total += _IDCT_C[u] * block[row + u] * _IDCT_COS[x][u]
            tmp[row + x] = total
    out = [0.0] * 64
    for x in range(8):
        for y in range(8):
            total = 0.0
            for v in range(8):
                total += _IDCT_C[v] * tmp[v * 8 + x] * _IDCT_COS[y][v]
            out[y * 8 + x] = total / 4
    return out


def _dequant(coeffs: list[int], quant: int) -> list[int]:
    spatial = [0] * 64
    for index, coeff in enumerate(coeffs):
        dest = ZIGZAG[index]
        if index == 0:
            value = coeff * QUANT[0]
        elif quant == 0:
            value = coeff * 2
        else:
            value = (coeff * QUANT[index] * quant + 4) >> 3
        spatial[dest] = max(-1024, min(1023, value))
    return spatial


def _clip(value: float) -> int:
    pixel = int(round(value + 128))
    if pixel < 0:
        return 0
    if pixel > 255:
        return 255
    return pixel


def decode_rgb(data: bytes, width: int | None = None, height: int | None = None) -> dict:
    frame = decode_blocks(data)
    if width is None or height is None:
        width, height = choose_size(frame["macroblocks"])
    need = ((width + 15) // 16) * ((height + 15) // 16)
    if need != frame["macroblocks"]:
        raise BsError(
            f"BS macroblock count {frame['macroblocks']} does not match {width}x{height}"
        )
    decoded = [_idct(_dequant(block, frame["quant"])) for block in frame["blocks"]]
    rgb = bytearray(width * height * 3)
    mb_w = (width + 15) // 16
    mb_h = (height + 15) // 16
    for mb in range(frame["macroblocks"]):
        base = mb * 6
        cr, cb, y1, y2, y3, y4 = decoded[base : base + 6]
        luma = (y1, y2, y3, y4)
        mx = mb // mb_h
        my = mb % mb_h
        for yy in range(16):
            for xx in range(16):
                px = mx * 16 + xx
                py = my * 16 + yy
                if px >= width or py >= height:
                    continue
                y = luma[(yy // 8) * 2 + (xx // 8)][(yy % 8) * 8 + (xx % 8)]
                chroma = (yy // 2) * 8 + (xx // 2)
                red = y + 1.402 * cr[chroma]
                green = y - 0.3437 * cb[chroma] - 0.7143 * cr[chroma]
                blue = y + 1.772 * cb[chroma]
                offset = (py * width + px) * 3
                rgb[offset : offset + 3] = bytes(
                    (_clip(red), _clip(green), _clip(blue))
                )
    return {
        "width": width,
        "height": height,
        "quant": frame["quant"],
        "version": frame["version"],
        "macroblocks": frame["macroblocks"],
        "rgb": bytes(rgb),
    }


def ppm_bytes(image: dict) -> bytes:
    header = f"P6\n{image['width']} {image['height']}\n255\n".encode("ascii")
    return header + image["rgb"]
