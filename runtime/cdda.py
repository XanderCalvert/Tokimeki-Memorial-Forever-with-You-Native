"""Read Track 2 CD-DA from a player dump.

Confirmed on the local Rev 4 dump: the cue marks Track 2 as AUDIO, and
`/CDROM/DADIR/TR02.DA` points at absolute LBA 298664, which is Track 1
sector count plus the 150-sector pregap. Playback uses the Track 2 bin.
"""
from __future__ import annotations

import struct
from pathlib import Path

import check_disc
from wav import pcm_wav

CDDA_RATE = 44100
CDDA_CHANNELS = 2
SECTOR = 2352


class CddaError(Exception):
    pass


def track2_path(dump_path: Path) -> Path:
    _cue, tracks = check_disc.resolve_tracks(Path(dump_path))
    if len(tracks) < 2:
        raise CddaError("dump has no Track 2")
    return tracks[1]


def first_audio_offset(data: bytes) -> int:
    for index in range(0, len(data) - 1, 2):
        if struct.unpack_from("<h", data, index)[0] != 0:
            return index - (index % 4)
    raise CddaError("Track 2 has no audio samples")


def load_track2(dump_path: Path, seconds: float | None = 8.0) -> dict:
    path = track2_path(dump_path)
    data = path.read_bytes()
    if len(data) % SECTOR:
        raise CddaError("Track 2 is not a multiple of 2352 bytes")
    start = first_audio_offset(data)
    pcm = data[start:]
    if seconds is not None:
        pcm = pcm[: int(seconds * CDDA_RATE) * 4]
    peak = 0
    for index in range(0, len(pcm) - 1, 2):
        peak = max(peak, abs(struct.unpack_from("<h", pcm, index)[0]))
    return {
        "kind": "cdda",
        "path": str(path),
        "sample_rate": CDDA_RATE,
        "channels": CDDA_CHANNELS,
        "seconds": len(pcm) / (CDDA_RATE * 4),
        "peak": peak,
        "wav": pcm_wav(pcm, CDDA_CHANNELS, CDDA_RATE),
        "source": "Track 2 AUDIO",
    }
