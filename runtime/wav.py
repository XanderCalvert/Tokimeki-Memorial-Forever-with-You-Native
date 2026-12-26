"""Pack decoded dump audio as WAV bytes for the native host."""
from __future__ import annotations

import struct


def pcm_wav(samples: bytes, channels: int, sample_rate: int, sample_width: int = 2) -> bytes:
    block_align = channels * sample_width
    byte_rate = sample_rate * block_align
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(samples),
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        byte_rate,
        block_align,
        sample_width * 8,
        b"data",
        len(samples),
    )
    return header + samples


def stereo_s16(left: list[int], right: list[int] | None = None) -> bytes:
    if right is None:
        right = left
    out = bytearray()
    for index, sample in enumerate(left):
        other = right[index] if index < len(right) else sample
        out += struct.pack("<hh", _clip(sample), _clip(other))
    return bytes(out)


def _clip(value: int) -> int:
    if value > 32767:
        return 32767
    if value < -32768:
        return -32768
    return int(value)
