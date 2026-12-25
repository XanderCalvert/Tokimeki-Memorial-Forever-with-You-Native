"""Load a PlayStation executable from the player's dump.

The PS-X EXE header is Confirmed on the local Rev 4 dump. PC code maps
the payload into a RAM image. It does not write the dump.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

PSX_MAGIC = b"PS-X EXE"
HEADER_SIZE = 2048
RAM_SIZE = 2 * 1024 * 1024
RAM_BASE = 0x80000000


class ExeError(Exception):
    pass


@dataclass
class ExeImage:
    path: str
    data: bytes
    pc0: int
    gp0: int
    t_addr: int
    t_size: int
    s_addr: int
    s_size: int
    payload: bytes
    ram: bytes


def parse_header(data: bytes) -> dict:
    if len(data) < HEADER_SIZE:
        raise ExeError("executable is shorter than the PS-X EXE header")
    if data[:8] != PSX_MAGIC:
        raise ExeError("missing PS-X EXE header")
    pc0, gp0, t_addr, t_size = struct.unpack_from("<IIII", data, 0x10)
    s_addr, s_size = struct.unpack_from("<II", data, 0x30)
    if t_size <= 0 or HEADER_SIZE + t_size > len(data):
        raise ExeError("executable payload size does not match the header")
    return {
        "pc0": pc0,
        "gp0": gp0,
        "t_addr": t_addr,
        "t_size": t_size,
        "s_addr": s_addr,
        "s_size": s_size,
    }


def load_exe(path: str, data: bytes, stack: int | None = None) -> ExeImage:
    header = parse_header(data)
    payload = data[HEADER_SIZE : HEADER_SIZE + header["t_size"]]
    ram = bytearray(RAM_SIZE)
    offset = header["t_addr"] - RAM_BASE
    if offset < 0 or offset + len(payload) > RAM_SIZE:
        raise ExeError("executable load address is outside PS1 RAM")
    ram[offset : offset + len(payload)] = payload
    s_addr = header["s_addr"] or (stack or 0)
    return ExeImage(
        path=path,
        data=data,
        pc0=header["pc0"],
        gp0=header["gp0"],
        t_addr=header["t_addr"],
        t_size=header["t_size"],
        s_addr=s_addr,
        s_size=header["s_size"],
        payload=payload,
        ram=bytes(ram),
    )


def read_ram(image: ExeImage, address: int, size: int) -> bytes:
    offset = address - RAM_BASE
    if offset < 0 or offset + size > len(image.ram):
        raise ExeError(f"RAM read outside image: {address:#010x}")
    return image.ram[offset : offset + size]
