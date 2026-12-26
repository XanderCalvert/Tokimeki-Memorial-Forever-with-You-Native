"""Play dump audio on the PC host.

WAV bytes stay in memory or a temporary file. Nothing is written back
to the dump, and decoded audio is not stored in the repository.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import cdda
import movie
import seq
import vab
import xa

SCENE_SEQ = "/CDROM/VAB_SEQ/FUJI_VOL"
SCENE_VOICE = "/CDROM/XA_G/FUJISAKI.XA"
SCENE_VOICE_CHANNEL = 0
SFX_BANK = "/CDROM/VAB_SE/COM_MIX"


class SoundError(Exception):
    pass


def play_wav(wav_bytes: bytes, wait: bool = False) -> Path:
    handle = tempfile.NamedTemporaryFile(prefix="tokimeki-native-", suffix=".wav", delete=False)
    path = Path(handle.name)
    handle.write(wav_bytes)
    handle.close()
    if sys.platform == "win32":
        import winsound

        flags = winsound.SND_FILENAME
        if not wait:
            flags |= winsound.SND_ASYNC
        winsound.PlaySound(str(path), flags)
    return path


def stop() -> None:
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(None, winsound.SND_PURGE)


def load_scene_audio(image, dump_path: Path) -> dict:
    bgm = seq.render(image, SCENE_SEQ, seconds=8.0)
    return {
        "kind": "scene",
        "bgm": bgm,
        "mapping": "Confirmed",
        "note": (
            "PSX.EXE character slot 0 points at FUJISAKI.XA and FUJI_VOL. "
            "The first-encounter voice clip ID is not Confirmed."
        ),
        "dump": str(dump_path),
    }


def load_boot_audio(image, dump_path: Path) -> dict:
    konami = movie.inspect_movie(image, movie.KONAMI_MOVIE)
    opening = movie.inspect_movie(image, movie.OPENING_MOVIE)
    title = cdda.load_track2(dump_path, seconds=6.0)
    return {
        "kind": "boot",
        "konami": konami,
        "opening": opening,
        "title": title,
        "mapping": "Highly likely",
        "note": (
            "Opening movies are Confirmed on the dump. Title CD-DA from Track 2 "
            "is Highly likely."
        ),
        "dump": str(dump_path),
    }


def load_named(image, dump_path: Path, kind: str, name: str | None = None) -> dict:
    if kind == "cdda":
        return cdda.load_track2(dump_path)
    if kind == "xa":
        path = name or SCENE_VOICE
        if not path.startswith("/"):
            path = "/CDROM/XA_G/" + path
            if not path.endswith(".XA"):
                path += ".XA"
        return xa.load_clip(image, path, seconds=None)
    if kind == "seq":
        stem = name or SCENE_SEQ
        if not stem.startswith("/"):
            stem = "/CDROM/VAB_SEQ/" + stem
        return seq.render(image, stem)
    if kind == "sfx":
        return vab.load_sfx(image, SFX_BANK)
    if kind == "movie":
        return movie.load_movie(image, name or "konami")
    raise SoundError(f"unknown audio kind: {kind}")
