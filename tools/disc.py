"""Read files from a player-supplied PlayStation cue/bin.

Track 1 is MODE2/2352. Form 1 user data is 2048 bytes per sector.
Form 2 user data is 2324 bytes and is used for XA audio and STR movie
sectors. The reader opens the dump, walks ISO9660 with resync for
non-conformant directory records, and returns file bytes. It writes
nothing.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

import check_disc

SECTOR = 2352
SYNC_LEN = 12
HEADER_LEN = 4
SUBHEADER_LEN = 8
DATA_OFFSET = SYNC_LEN + HEADER_LEN + SUBHEADER_LEN
FORM1_DATA_LEN = 2048
FORM2_DATA_LEN = 2324
SUBMODE_FORM2 = 0x20
EXPECTED_SYNC = b"\x00" + b"\xff" * 10 + b"\x00"
PVD_LBA = 16


@dataclass
class DirEntry:
    name: str
    path: str
    extent: int
    size: int
    is_dir: bool
    children: list[DirEntry] = field(default_factory=list)


class DiscError(Exception):
    pass


class DiscImage:
    def __init__(self, track1: Path):
        self.track1 = track1.resolve()
        self._handle = self.track1.open("rb")
        self._size = self.track1.stat().st_size
        if self._size % SECTOR != 0:
            self.close()
            raise DiscError(f"track is not a multiple of {SECTOR} bytes: {self.track1}")
        self.sector_count = self._size // SECTOR
        self.root = self._read_root()

    @classmethod
    def open(cls, target: Path) -> DiscImage:
        _cue, tracks = check_disc.resolve_tracks(Path(target))
        if not tracks:
            raise DiscError(f"no tracks in {target}")
        return cls(tracks[0])

    def close(self) -> None:
        handle = getattr(self, "_handle", None)
        if handle is not None:
            handle.close()
            self._handle = None

    def __enter__(self) -> DiscImage:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def read_raw_sector(self, lba: int) -> bytes:
        if lba < 0 or lba >= self.sector_count:
            raise DiscError(f"LBA {lba} is outside the track")
        self._handle.seek(lba * SECTOR)
        raw = self._handle.read(SECTOR)
        if len(raw) != SECTOR:
            raise DiscError(f"short read at LBA {lba}")
        return raw

    def sector_info(self, lba: int) -> dict:
        raw = self.read_raw_sector(lba)
        sync_ok = raw[:SYNC_LEN] == EXPECTED_SYNC
        mode = raw[SYNC_LEN + 3]
        submode = raw[DATA_OFFSET - SUBHEADER_LEN + 2]
        return {
            "lba": lba,
            "sync_ok": sync_ok,
            "mode": mode,
            "submode": submode,
            "form2": bool(submode & SUBMODE_FORM2),
        }

    def read_form1(self, lba: int) -> bytes:
        info = self.sector_info(lba)
        if not info["sync_ok"]:
            raise DiscError(f"bad sync at LBA {lba}")
        if info["mode"] != 2:
            raise DiscError(f"LBA {lba} is not MODE2")
        if info["form2"]:
            raise DiscError(f"LBA {lba} is Form 2")
        raw = self.read_raw_sector(lba)
        return raw[DATA_OFFSET : DATA_OFFSET + FORM1_DATA_LEN]

    def read_form1_range(self, lba: int, size: int) -> bytes:
        if size < 0:
            raise DiscError("negative size")
        sectors = (size + FORM1_DATA_LEN - 1) // FORM1_DATA_LEN
        chunks = [self.read_form1(lba + index) for index in range(sectors)]
        return b"".join(chunks)[:size]

    def find(self, path: str) -> DirEntry:
        wanted = normalize_path(path)
        for entry in flatten(self.root):
            if entry.path == wanted:
                return entry
        raise DiscError(f"file not found: {path}")

    def file_sector_count(self, entry: DirEntry) -> int:
        return (entry.size + FORM1_DATA_LEN - 1) // FORM1_DATA_LEN

    def read_form2(self, lba: int) -> bytes:
        info = self.sector_info(lba)
        if not info["sync_ok"]:
            raise DiscError(f"bad sync at LBA {lba}")
        if info["mode"] != 2:
            raise DiscError(f"LBA {lba} is not MODE2")
        if not info["form2"]:
            raise DiscError(f"LBA {lba} is Form 1")
        raw = self.read_raw_sector(lba)
        return raw[DATA_OFFSET : DATA_OFFSET + FORM2_DATA_LEN]

    def read_file(self, path: str) -> bytes:
        entry = self.find(path)
        if entry.is_dir:
            raise DiscError(f"{path} is a directory")
        info = self.sector_info(entry.extent)
        if info["form2"]:
            raise DiscError(f"{entry.path} starts on a Form 2 sector")
        return self.read_form1_range(entry.extent, entry.size)

    def _read_root(self) -> DirEntry:
        pvd = self.read_form1(PVD_LBA)
        if pvd[0] != 1 or pvd[1:6] != b"CD001":
            raise DiscError("Track 1 has no ISO9660 primary volume descriptor")
        record = pvd[156:190]
        root = DirEntry(
            name="/",
            path="/",
            extent=struct.unpack_from("<I", record, 2)[0],
            size=struct.unpack_from("<I", record, 10)[0],
            is_dir=True,
        )
        self._walk(root)
        return root

    def _walk(self, directory: DirEntry) -> None:
        data = self.read_form1_range(directory.extent, directory.size)
        offset = 0
        while offset < len(data):
            if not valid_record(data, offset):
                offset += 2
                continue
            rec_len = data[offset]
            record = data[offset : offset + rec_len]
            name_len = record[32]
            name_raw = record[33 : 33 + name_len]
            if name_len == 1 and name_raw in (b"\x00", b"\x01"):
                offset += rec_len
                continue
            flags = record[25]
            is_dir = bool(flags & 0x02)
            name = name_raw.decode("ascii", errors="replace")
            if not is_dir and ";" in name:
                name = name.split(";", 1)[0]
            child = DirEntry(
                name=name,
                path=directory.path.rstrip("/") + "/" + name,
                extent=struct.unpack_from("<I", record, 2)[0],
                size=struct.unpack_from("<I", record, 10)[0],
                is_dir=is_dir,
            )
            directory.children.append(child)
            if is_dir:
                self._walk(child)
            offset += rec_len


def valid_record(data: bytes, offset: int) -> bool:
    if offset + 34 > len(data):
        return False
    rec_len = data[offset]
    if rec_len < 34 or offset + rec_len > len(data):
        return False
    flags = data[offset + 25]
    if flags & ~0x83:
        return False
    name_len = data[offset + 32]
    if name_len < 1 or name_len > 31 or offset + 33 + name_len > len(data):
        return False
    name = data[offset + 33 : offset + 33 + name_len]
    if name in (b"\x00", b"\x01"):
        return True
    return all(
        chr(byte).isascii() and (chr(byte).isalnum() or chr(byte) in "._;")
        for byte in name
    )


def normalize_path(path: str) -> str:
    cleaned = path.replace("\\", "/").strip()
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned
    if cleaned != "/" and cleaned.endswith("/"):
        cleaned = cleaned[:-1]
    parts = []
    for part in cleaned.split("/"):
        if not part or part == ".":
            continue
        if ";" in part:
            part = part.split(";", 1)[0]
        parts.append(part.upper())
    return "/" + "/".join(parts) if parts else "/"


def flatten(entry: DirEntry):
    if not entry.is_dir:
        yield entry
    for child in entry.children:
        yield from flatten(child)
