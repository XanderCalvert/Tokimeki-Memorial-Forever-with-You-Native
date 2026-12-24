"""Read Sony VAB sample banks from a player dump.

Confirmed on the local Rev 4 dump: `.VH` files start with `pBAV`
version 6. The VAG size table is 256 little-endian sizes in 8-byte
units. `.VB` holds SPU ADPCM sample data.
"""
from __future__ import annotations

import math
import struct

from wav import pcm_wav, stereo_s16

VAB_MAGIC = b"pBAV"
SPU_FILTERS = ((0, 0), (60, 0), (115, -52), (98, -55), (122, -60))
SPU_RATE = 44100


class VabError(Exception):
    pass


def _clip(value: int) -> int:
    if value > 32767:
        return 32767
    if value < -32768:
        return -32768
    return value


def decode_vag(data: bytes) -> list[int]:
    samples: list[int] = []
    hist0 = 0
    hist1 = 0
    for offset in range(0, len(data) - 15, 16):
        header = data[offset]
        flags = data[offset + 1]
        shift = header & 0x0F
        filt = (header >> 4) & 0x0F
        coeff0, coeff1 = SPU_FILTERS[filt] if filt < 5 else (0, 0)
        block = data[offset + 2 : offset + 16]
        for index in range(28):
            packed = block[index // 2]
            nibble = packed & 0x0F if index % 2 == 0 else packed >> 4
            if nibble >= 8:
                nibble -= 16
            value = (nibble << 12) >> shift
            value += (hist0 * coeff0 + hist1 * coeff1 + 32) // 64
            value = _clip(value)
            hist1 = hist0
            hist0 = value
            samples.append(value)
        if flags & 1:
            break
    return samples


def parse_vh(vh: bytes) -> dict:
    if len(vh) < 32 or vh[:4] != VAB_MAGIC:
        raise VabError("VH file is missing pBAV magic")
    version = struct.unpack_from("<I", vh, 4)[0]
    fsize = struct.unpack_from("<I", vh, 12)[0]
    programs, tones, vags = struct.unpack_from("<HHH", vh, 18)
    master_vol = vh[24]
    table_off = 32 + 128 * 16 + programs * 16 * 32
    if table_off + 512 > len(vh):
        raise VabError("VH file is shorter than its VAG size table")
    sizes = list(struct.unpack_from("<256H", vh, table_off))
    tone_off = 32 + 128 * 16
    parsed_tones = []
    for index in range(programs * 16):
        raw = vh[tone_off + index * 32 : tone_off + index * 32 + 32]
        if len(raw) < 32:
            break
        parsed_tones.append(
            {
                "program": index // 16,
                "tone": index % 16,
                "vol": raw[2],
                "pan": raw[3],
                "center": raw[4],
                "shift": raw[5],
                "min": raw[6],
                "max": raw[7],
                "vag": struct.unpack_from("<H", raw, 22)[0],
            }
        )
    parsed_programs = []
    for index in range(128):
        raw = vh[32 + index * 16 : 32 + index * 16 + 16]
        parsed_programs.append(
            {
                "tones": raw[0],
                "vol": raw[1],
                "pan": raw[3],
            }
        )
    return {
        "version": version,
        "fsize": fsize,
        "programs": programs,
        "tones": tones,
        "vags": vags,
        "master_vol": master_vol,
        "sizes": sizes,
        "tone_table": parsed_tones,
        "program_table": parsed_programs,
        "table_off": table_off,
    }


def load_bank(image, stem: str) -> dict:
    if stem.endswith(".VH") or stem.endswith(".VB"):
        stem = stem.rsplit(".", 1)[0]
    vh_path = stem + ".VH"
    vb_path = stem + ".VB"
    vh = image.read_file(vh_path)
    vb = image.read_file(vb_path)
    header = parse_vh(vh)
    samples = []
    offset = 0
    for vag in range(1, header["vags"] + 1):
        size = header["sizes"][vag] * 8
        blob = vb[offset : offset + size]
        pcm = decode_vag(blob)
        samples.append(pcm)
        offset += size
    header["vh_path"] = image.find(vh_path).path
    header["vb_path"] = image.find(vb_path).path
    header["samples"] = samples
    header["vb_size"] = len(vb)
    return header


def find_tone(bank: dict, program: int, note: int) -> dict | None:
    matches = [
        tone
        for tone in bank["tone_table"]
        if tone["program"] == program and tone["vag"] > 0
    ]
    if not matches:
        matches = [tone for tone in bank["tone_table"] if tone["vag"] > 0]
    ranged = [
        tone
        for tone in matches
        if tone["min"] <= note <= tone["max"] or tone["max"] == 0
    ]
    pool = ranged or matches
    if not pool:
        return None
    return min(pool, key=lambda tone: abs(tone["center"] - note))


def vag_samples(bank: dict, vag: int) -> list[int]:
    if vag < 1 or vag > len(bank["samples"]):
        raise VabError(f"VAG {vag} is outside the bank")
    return bank["samples"][vag - 1]


def load_sfx(image, stem: str = "/CDROM/VAB_SE/COM_MIX", vag: int = 1) -> dict:
    bank = load_bank(image, stem)
    samples = vag_samples(bank, vag)
    pcm = stereo_s16(samples)
    peak = max((abs(sample) for sample in samples), default=0)
    rms = math.sqrt(sum(sample * sample for sample in samples) / max(1, len(samples)))
    return {
        "kind": "sfx",
        "path": bank["vh_path"],
        "vb": bank["vb_path"],
        "vag": vag,
        "sample_rate": SPU_RATE,
        "channels": 2,
        "seconds": len(samples) / SPU_RATE,
        "peak": peak,
        "rms": rms,
        "wav": pcm_wav(pcm, 2, SPU_RATE),
        "source": "VAB sound-effect bank",
    }
