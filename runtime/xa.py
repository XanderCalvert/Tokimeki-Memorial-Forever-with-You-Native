"""Decode CD-XA ADPCM audio from a player dump.

Confirmed on the local Rev 4 dump: `/CDROM/XA_G/*.XA` files start on
Form 2 sectors. Heroine and `ETC.XA` coding is `0x04`. `BGM378.XA` and
STR movie audio coding is `0x01`. Coding bits: bit 0 stereo, bit 1
18900 Hz when set, bit 2 8-bit samples. Clip boundaries follow the
sector file number.
"""
from __future__ import annotations

import math

from wav import pcm_wav, stereo_s16

XA_FILTERS = ((0, 0), (60, 0), (115, -52), (98, -55))
XA_GROUPS = 18
XA_GROUP_LEN = 128
XA_PAYLOAD = 8 + XA_GROUPS * XA_GROUP_LEN


class XaError(Exception):
    pass


def coding_info(coding: int) -> dict:
    return {
        "coding": coding,
        "stereo": bool(coding & 1),
        "sample_rate": 18900 if coding & 2 else 37800,
        "bits": 8 if coding & 4 else 4,
    }


def _clip(value: int) -> int:
    if value > 32767:
        return 32767
    if value < -32768:
        return -32768
    return value


def decode_sector(form2: bytes, coding: int, state: dict) -> tuple[list[int], list[int]]:
    if len(form2) < XA_PAYLOAD:
        raise XaError("XA sector is shorter than 18 sound groups")
    info = coding_info(coding)
    data = form2[8:XA_PAYLOAD]
    left: list[int] = []
    right: list[int] = []
    eight = info["bits"] == 8
    stereo = info["stereo"]
    unit_count = 4 if eight else 8
    for group_index in range(XA_GROUPS):
        group = data[group_index * XA_GROUP_LEN : (group_index + 1) * XA_GROUP_LEN]
        params = group[:16]
        body = group[16:]
        if eight:
            shifts = [params[index] for index in range(4)]
        else:
            shifts = [params[index] for index in (0, 1, 2, 3, 8, 9, 10, 11)]
        units: list[list[int]] = [[] for _ in range(unit_count)]
        if eight:
            for sample in range(28):
                for unit in range(4):
                    units[unit].append(body[sample * 4 + unit])
        else:
            for sample in range(28):
                word = body[sample * 4 : sample * 4 + 4]
                for unit in range(8):
                    nibble = (word[unit // 2] >> (4 * (unit % 2))) & 0x0F
                    if nibble >= 8:
                        nibble -= 16
                    units[unit].append(nibble)
        decoded: list[list[int]] = []
        for unit in range(unit_count):
            param = shifts[unit]
            shift = param & 0x0F
            filt = (param >> 4) & 3
            coeff0, coeff1 = XA_FILTERS[filt]
            channel = 0 if (not stereo or unit % 2 == 0) else 1
            hist = state[channel]
            out: list[int] = []
            for sample in units[unit]:
                if eight:
                    value = sample if sample < 128 else sample - 256
                    value <<= 8
                else:
                    value = sample << 12
                value >>= shift
                value += (hist[0] * coeff0 + hist[1] * coeff1 + 32) // 64
                value = _clip(value)
                hist[1] = hist[0]
                hist[0] = value
                out.append(value)
            decoded.append(out)
        if stereo:
            for index in range(0, unit_count, 2):
                left.extend(decoded[index])
                right.extend(decoded[index + 1])
        else:
            for unit in range(unit_count):
                left.extend(decoded[unit])
    if not stereo:
        right = list(left)
    return left, right


def sector_is_silent(raw: bytes) -> bool:
    payload = raw[32:80]
    return all(byte in (0, 0x0C) for byte in payload)


def load_clip(
    image,
    path: str,
    channel: int = 0,
    seconds: float | None = None,
    file_id: int | None = None,
) -> dict:
    entry = image.find(path)
    info = image.sector_info(entry.extent)
    if not info["form2"]:
        raise XaError(f"{path} does not start on a Form 2 sector")
    count = image.file_sector_count(entry)
    start = None
    coding = None
    clip_id = None
    for index in range(count):
        raw = image.read_raw_sector(entry.extent + index)
        if raw[17] != channel:
            continue
        if sector_is_silent(raw):
            continue
        if file_id is not None and raw[16] != file_id:
            continue
        start = index
        coding = raw[19]
        clip_id = raw[16]
        break
    if start is None or coding is None or clip_id is None:
        raise XaError(f"{path} channel {channel} has no audio")
    details = coding_info(coding)
    limit = None if seconds is None else int(seconds * details["sample_rate"])
    state = {0: [0, 0], 1: [0, 0]}
    left: list[int] = []
    right: list[int] = []
    silent_run = 0
    used = 0
    for index in range(start, count):
        raw = image.read_raw_sector(entry.extent + index)
        if raw[17] != channel:
            continue
        if raw[16] != clip_id:
            break
        if sector_is_silent(raw):
            silent_run += 1
            if used and silent_run >= 2:
                break
            continue
        silent_run = 0
        sector_left, sector_right = decode_sector(
            image.read_form2(entry.extent + index), raw[19], state
        )
        left.extend(sector_left)
        right.extend(sector_right)
        used += 1
        if raw[18] & 0x80:
            break
        if limit is not None and len(left) >= limit:
            break
    if limit is not None:
        left = left[:limit]
        right = right[:limit]
    pcm = stereo_s16(left, right)
    peak = max((abs(sample) for sample in left), default=0)
    rms = math.sqrt(sum(sample * sample for sample in left) / max(1, len(left)))
    return {
        "kind": "xa",
        "path": entry.path,
        "channel": channel,
        "file_id": clip_id,
        "coding": coding,
        "sample_rate": details["sample_rate"],
        "channels": 2,
        "bits": details["bits"],
        "stereo_source": details["stereo"],
        "seconds": len(left) / details["sample_rate"],
        "peak": peak,
        "rms": rms,
        "sectors": used,
        "wav": pcm_wav(pcm, 2, details["sample_rate"]),
        "source": "Track 1 Form 2 XA",
    }


def decode_audio_sectors(sectors: list[tuple[bytes, int]]) -> dict:
    if not sectors:
        raise XaError("no XA audio sectors")
    coding = sectors[0][1]
    details = coding_info(coding)
    state = {0: [0, 0], 1: [0, 0]}
    left: list[int] = []
    right: list[int] = []
    for form2, sector_coding in sectors:
        sector_left, sector_right = decode_sector(form2, sector_coding, state)
        left.extend(sector_left)
        right.extend(sector_right)
    pcm = stereo_s16(left, right)
    peak = max((abs(sample) for sample in left), default=0)
    return {
        "coding": coding,
        "sample_rate": details["sample_rate"],
        "seconds": len(left) / details["sample_rate"] if details["sample_rate"] else 0,
        "peak": peak,
        "samples": len(left),
        "wav": pcm_wav(pcm, 2, details["sample_rate"]),
        "pcm": pcm,
    }
