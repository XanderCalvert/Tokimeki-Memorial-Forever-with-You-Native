"""Decode STR movies from a player dump.

Confirmed on the local Rev 4 dump: `/KONAMIC3.STR` and `/OPENXA.STR`
use the STR magic `0x0160`. Video sectors are Form 1 with a 32-byte
STR header and 2016 bytes of MDEC payload. Audio sectors are Form 2
XA. Frame payloads reuse the BS/MDEC decoder.
"""
from __future__ import annotations

import struct

import bs
import xa

STR_MAGIC = 0x0160
VIDEO_HEADER = 32
VIDEO_PAYLOAD = 2016
KONAMI_MOVIE = "/KONAMIC3.STR"
OPENING_MOVIE = "/OPENXA.STR"


class MovieError(Exception):
    pass


def movie_path(name: str) -> str:
    key = name.lower().strip()
    if key in ("konami", "konamic3", KONAMI_MOVIE.lower()):
        return KONAMI_MOVIE
    if key in ("open", "opening", "openxa", OPENING_MOVIE.lower()):
        return OPENING_MOVIE
    raise MovieError(f"unknown movie: {name}")


def _video_header(raw: bytes) -> dict:
    magic = struct.unpack_from("<H", raw, 24)[0]
    if magic != STR_MAGIC:
        raise MovieError("STR sector is missing magic 0x0160")
    chunk, chunks = struct.unpack_from("<HH", raw, 28)
    frame = struct.unpack_from("<I", raw, 32)[0]
    size = struct.unpack_from("<I", raw, 36)[0]
    width, height = struct.unpack_from("<HH", raw, 40)
    return {
        "chunk": chunk,
        "chunks": chunks,
        "frame": frame,
        "size": size,
        "width": width,
        "height": height,
        "payload": raw[24 + VIDEO_HEADER : 24 + VIDEO_HEADER + VIDEO_PAYLOAD],
    }


def inspect_movie(image, path: str) -> dict:
    entry = image.find(path)
    frames = set()
    audio = 0
    video = 0
    width = height = None
    count = image.file_sector_count(entry)
    for index in range(count):
        raw = image.read_raw_sector(entry.extent + index)
        if raw[18] & 0x20:
            audio += 1
            continue
        if struct.unpack_from("<H", raw, 24)[0] != STR_MAGIC:
            continue
        video += 1
        header = _video_header(raw)
        frames.add(header["frame"])
        if width is None:
            width, height = header["width"], header["height"]
    if not frames:
        raise MovieError(f"{path} has no video frames")
    return {
        "path": entry.path,
        "lba": entry.extent,
        "size": entry.size,
        "sectors": count,
        "video_sectors": video,
        "audio_sectors": audio,
        "frames": len(frames),
        "first_frame": min(frames),
        "last_frame": max(frames),
        "width": width,
        "height": height,
    }


def iter_frames(image, path: str):
    entry = image.find(path)
    pending: dict[int, dict] = {}
    count = image.file_sector_count(entry)
    for index in range(count):
        raw = image.read_raw_sector(entry.extent + index)
        if raw[18] & 0x20:
            continue
        if struct.unpack_from("<H", raw, 24)[0] != STR_MAGIC:
            continue
        header = _video_header(raw)
        record = pending.setdefault(
            header["frame"],
            {
                "size": header["size"],
                "chunks": header["chunks"],
                "width": header["width"],
                "height": header["height"],
                "parts": {},
            },
        )
        record["parts"][header["chunk"]] = header["payload"]
        if len(record["parts"]) < record["chunks"]:
            continue
        blob = b"".join(record["parts"][part] for part in range(record["chunks"]))
        blob = blob[: record["size"]]
        decoded = bs.decode_rgb(blob, record["width"], record["height"])
        yield {
            "frame": header["frame"],
            "width": decoded["width"],
            "height": decoded["height"],
            "rgb": decoded["rgb"],
        }
        del pending[header["frame"]]


def decode_frame(image, path: str, frame_number: int) -> dict:
    for frame in iter_frames(image, path):
        if frame["frame"] == frame_number:
            return frame
        if frame["frame"] > frame_number:
            break
    raise MovieError(f"{path} has no frame {frame_number}")


def load_movie_audio(image, path: str) -> dict:
    entry = image.find(path)
    sectors = []
    count = image.file_sector_count(entry)
    for index in range(count):
        raw = image.read_raw_sector(entry.extent + index)
        if raw[18] & 0x20:
            sectors.append((image.read_form2(entry.extent + index), raw[19]))
    decoded = xa.decode_audio_sectors(sectors)
    decoded["kind"] = "movie_audio"
    decoded["path"] = entry.path
    decoded["channels"] = 2
    decoded["source"] = "STR Form 2 XA"
    return decoded


def load_movie(image, name: str, preview_frame: int | None = None) -> dict:
    path = movie_path(name) if not name.startswith("/") else name
    info = inspect_movie(image, path)
    audio = load_movie_audio(image, path)
    fps = info["frames"] / audio["seconds"] if audio["seconds"] else 15.0
    preview_at = preview_frame
    if preview_at is None:
        preview_at = min(info["last_frame"], max(info["first_frame"], 20))
    preview = decode_frame(image, path, preview_at)
    return {
        "kind": "movie",
        "path": info["path"],
        "info": info,
        "audio": audio,
        "fps": fps,
        "preview": preview,
        "wav": audio["wav"],
        "sample_rate": audio["sample_rate"],
        "seconds": audio["seconds"],
        "peak": audio["peak"],
        "source": "STR movie",
    }
