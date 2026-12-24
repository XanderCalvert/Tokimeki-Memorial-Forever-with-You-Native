"""Play Konami-prefixed Sony SEQ music through a VAB bank.

Confirmed on the local Rev 4 dump: `.SEQ` files keep an 80-byte Konami
prefix, then a Sony `pQES` header. Events after that header are
MIDI-like, with running status, program changes, notes, and controllers.
"""
from __future__ import annotations

import math
import struct

import vab
from wav import pcm_wav, stereo_s16

SEQ_MAGIC = b"pQES"
PREFIX_LEN = 80
OUT_RATE = 44100


class SeqError(Exception):
    pass


def _clip_sample(value: int) -> int:
    if value > 32767:
        return 32767
    if value < -32768:
        return -32768
    return value


def _vlq(data: bytes, index: int) -> tuple[int, int]:
    value = 0
    while index < len(data):
        byte = data[index]
        index += 1
        value = (value << 7) | (byte & 0x7F)
        if byte < 0x80:
            return value, index
    raise SeqError("SEQ ended inside a delta time")


def parse_seq(data: bytes) -> dict:
    magic_at = data.find(SEQ_MAGIC)
    if magic_at < 0:
        raise SeqError("SEQ file has no pQES header")
    body = data[magic_at:]
    if len(body) < 16:
        raise SeqError("SEQ header is truncated")
    version = struct.unpack_from(">I", body, 4)[0]
    resolution = struct.unpack_from(">H", body, 8)[0]
    tempo = int.from_bytes(body[10:13], "big")
    index = 15
    running = None
    tick = 0
    events = []
    while index < len(body):
        delta, index = _vlq(body, index)
        tick += delta
        if index >= len(body):
            break
        status = body[index]
        if status < 0x80:
            if running is None:
                raise SeqError("SEQ running status is missing")
            status = running
        else:
            index += 1
            running = status
        if status == 0xFF:
            if index >= len(body):
                break
            meta = body[index]
            index += 1
            length = body[index]
            index += 1
            payload = body[index : index + length]
            index += length
            events.append({"tick": tick, "type": "meta", "meta": meta, "data": payload})
            if meta == 0x2F:
                break
            if meta == 0x51 and len(payload) == 3:
                tempo = int.from_bytes(payload, "big")
            continue
        kind = status & 0xF0
        channel = status & 0x0F
        if kind in (0xC0, 0xD0):
            if index >= len(body):
                break
            events.append(
                {
                    "tick": tick,
                    "type": "program" if kind == 0xC0 else "pressure",
                    "channel": channel,
                    "value": body[index],
                }
            )
            index += 1
            continue
        if kind == 0xF0:
            break
        if index + 1 >= len(body):
            break
        first = body[index]
        second = body[index + 1]
        index += 2
        if kind == 0x90:
            events.append(
                {
                    "tick": tick,
                    "type": "note_off" if second == 0 else "note_on",
                    "channel": channel,
                    "note": first,
                    "velocity": second,
                }
            )
        elif kind == 0x80:
            events.append(
                {
                    "tick": tick,
                    "type": "note_off",
                    "channel": channel,
                    "note": first,
                    "velocity": second,
                }
            )
        elif kind == 0xB0:
            events.append(
                {
                    "tick": tick,
                    "type": "control",
                    "channel": channel,
                    "control": first,
                    "value": second,
                }
            )
        else:
            events.append(
                {
                    "tick": tick,
                    "type": "other",
                    "status": status,
                    "channel": channel,
                }
            )
    return {
        "prefix": magic_at,
        "version": version,
        "resolution": resolution or 480,
        "tempo": tempo or 500000,
        "events": events,
    }


def _resample(samples: list[int], step: float, count: int, start: float) -> tuple[list[int], float]:
    out = []
    position = start
    last = len(samples) - 1
    for _ in range(count):
        if position >= last:
            out.append(0)
            position += step
            continue
        left = int(position)
        frac = position - left
        value = samples[left] + (samples[left + 1] - samples[left]) * frac
        out.append(int(value))
        position += step
    return out, position


def render(image, stem: str, seconds: float = 8.0) -> dict:
    if stem.endswith(".SEQ"):
        seq_path = stem
        bank_stem = stem.rsplit(".", 1)[0]
    else:
        seq_path = stem + ".SEQ"
        bank_stem = stem
    parsed = parse_seq(image.read_file(seq_path))
    bank = vab.load_bank(image, bank_stem)
    total = int(seconds * OUT_RATE)
    mix = [0] * total
    programs = [0] * 16
    volumes = [100] * 16
    pans = [64] * 16
    voices: list[dict] = []
    tempo = parsed["tempo"]
    resolution = parsed["resolution"]
    tick = 0
    sample_at = 0

    def ticks_to_samples(delta_ticks: int, current_tempo: int) -> int:
        seconds_delta = (delta_ticks * current_tempo) / (resolution * 1_000_000)
        return int(seconds_delta * OUT_RATE)

    def mix_until(target: int) -> None:
        nonlocal voices
        if target <= sample_at:
            return
        alive = []
        for voice in voices:
            count = target - sample_at
            chunk, position = _resample(
                voice["samples"], voice["step"], count, voice["position"]
            )
            gain = voice["gain"]
            pan = voice["pan"]
            left_gain = gain * (1.0 if pan <= 64 else (127 - pan) / 63)
            right_gain = gain * (1.0 if pan >= 64 else pan / 64)
            voice["left_gain"] = left_gain
            voice["right_gain"] = right_gain
            for offset, sample in enumerate(chunk):
                dest = sample_at + offset
                if dest >= total:
                    break
                mix[dest] += int(sample * gain)
            voice["position"] = position
            if position < len(voice["samples"]) - 1 and not voice.get("stopped"):
                alive.append(voice)
        voices = alive

    events = parsed["events"]
    event_index = 0
    while sample_at < total and event_index < len(events):
        event = events[event_index]
        next_sample = min(total, sample_at + ticks_to_samples(event["tick"] - tick, tempo))
        mix_until(next_sample)
        sample_at = next_sample
        tick = event["tick"]
        kind = event["type"]
        if kind == "program":
            programs[event["channel"]] = event["value"]
        elif kind == "control":
            if event["control"] == 7:
                volumes[event["channel"]] = event["value"]
            elif event["control"] == 10:
                pans[event["channel"]] = event["value"]
        elif kind == "note_on":
            tone = vab.find_tone(bank, programs[event["channel"]], event["note"])
            if tone is not None:
                samples = vab.vag_samples(bank, tone["vag"])
                center = tone["center"] or 60
                step = 2 ** ((event["note"] - center) / 12)
                gain = (event["velocity"] / 127) * (volumes[event["channel"]] / 127)
                gain *= (tone["vol"] or 127) / 127
                voices.append(
                    {
                        "channel": event["channel"],
                        "note": event["note"],
                        "samples": samples,
                        "position": 0.0,
                        "step": max(step, 0.125),
                        "gain": gain * 0.35,
                        "pan": pans[event["channel"]],
                    }
                )
        elif kind == "note_off":
            for voice in voices:
                if voice["channel"] == event["channel"] and voice["note"] == event["note"]:
                    voice["stopped"] = True
        elif kind == "meta" and event["meta"] == 0x51 and len(event["data"]) == 3:
            tempo = int.from_bytes(event["data"], "big")
        event_index += 1
    mix_until(total)
    clipped = [_clip_sample(sample) for sample in mix]
    peak = max((abs(sample) for sample in clipped), default=0)
    rms = math.sqrt(sum(sample * sample for sample in clipped) / max(1, len(clipped)))
    pcm = stereo_s16(clipped)
    return {
        "kind": "seq",
        "path": image.find(seq_path).path,
        "vh": bank["vh_path"],
        "vb": bank["vb_path"],
        "sample_rate": OUT_RATE,
        "channels": 2,
        "seconds": seconds,
        "peak": peak,
        "rms": rms,
        "events": len(events),
        "prefix": parsed["prefix"],
        "wav": pcm_wav(pcm, 2, OUT_RATE),
        "source": "VAB/SEQ bank",
    }
