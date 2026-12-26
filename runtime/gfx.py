"""Load Rev 4 graphics from a player dump and compose dialogue and hub screens.

Confirmed on the local Rev 4 dump: dialogue uses `BS/D_01_49.BS` and
`BUSTUP/HU01.BIN`; the mint checker and hub command icons sit on
`FUKUTEST/MAINROM.NBN`; date, weekday, and stat glyphs sit on
`FUKUTEST/EXAMINE.NBN`; palettes sit in `PSX.EXE`. `BS/X_02_07.BS` is
the day view of the hub bedroom window. Night lighting for that window
is not Confirmed.

Layout of the 320x240 screens follows the original composition. Exact
MIPS placement is not Confirmed.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
RUNTIME = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

import bs
import bustup
import calendar as calendar_mod
import disc
import exe
import nbn

SCREEN_W = 320
SCREEN_H = 240
CLUT_BANK = 0x800C5EF0
CHECKER_CLUT = 0x800C6210
STREET_PATH = "/CDROM/BS/D_01_49.BS"
ROOM_PATH = "/CDROM/BS/X_02_07.BS"
BUST_PATH = "/CDROM/BUSTUP/HU01.BIN"
MAINROM_PATH = "/CDROM/FUKUTEST/MAINROM.NBN"
EXAMINE_PATH = "/CDROM/FUKUTEST/EXAMINE.NBN"
EXE_PATH = "PSX.EXE"

# Confirmed glyph columns on EXAMINE.NBN with palette 8.
DIGIT_Y = 0
DIGIT_H = 13
DIGIT_BOXES = (
    (0, 6),
    (8, 14),
    (16, 22),
    (24, 30),
    (32, 37),
    (40, 46),
    (48, 54),
    (56, 62),
    (64, 70),
    (72, 78),
)
MONTH_BOX = (113, 122)
WEEK_Y = 16
WEEK_H = 16
WEEK_BOXES = {
    "fire": (0, 11),
    "water": (16, 27),
    "wood": (32, 43),
    "metal": (48, 59),
    "earth": (64, 75),
    "sun": (81, 90),
}
YEAR_BOX = (96, 107)
DAY_BOX = (81, 90)
CHECKER_TILE = (0, 769, 16, 16)
ICON_ORIGIN = (2, 0)
ICON_W = 24
ICON_H = 16
ICON_PITCH_X = 24
ICON_PITCH_Y = 16
WOOD_TILE = (35, 171, 8, 8)
ROOM_CROP = (40, 20, 200, 140)
# Highly likely EXAMINE pal1 command-style icons. Exact 3x4 hub order is not Confirmed.
HUB_ICONS = (
    (32, 80, 16, 16),
    (16, 49, 16, 16),
    (64, 48, 16, 16),
    (48, 48, 16, 16),
    (64, 48, 16, 16),
    (112, 64, 16, 16),
    (80, 80, 16, 16),
    (96, 80, 16, 16),
    (0, 80, 16, 16),
    (16, 80, 16, 16),
    (112, 80, 16, 16),
    (0, 80, 16, 16),
)
# Highly likely pal6 stat labels on EXAMINE.NBN.
STAT_LABELS = (
    ((96, 128, 16, 12), "100"),
    ((112, 128, 16, 12), "040"),
    ((112, 142, 16, 12), "040"),
    ((96, 142, 16, 12), "040"),
    ((96, 156, 16, 12), "040"),
    ((112, 156, 16, 12), "032"),
    ((96, 182, 16, 12), "060"),
    ((112, 182, 16, 12), "005"),
    ((96, 208, 32, 12), "000"),
)


class GfxError(Exception):
    pass


def ppm_bytes(image: dict) -> bytes:
    header = f"P6\n{image['width']} {image['height']}\n255\n".encode("ascii")
    return header + image["rgb"]


def load_clut(ram: bytes, address: int, count: int = 16) -> list[tuple[int, int, int]]:
    offset = address - exe.RAM_BASE
    if offset < 0 or offset + count * 2 > len(ram):
        raise GfxError(f"CLUT outside executable RAM: {address:#010x}")
    return [
        nbn.rgb555(struct.unpack_from("<H", ram, offset + index * 2)[0])
        for index in range(count)
    ]


def blank_screen(colour: tuple[int, int, int] = (0, 0, 0)) -> dict:
    rgb = bytearray(SCREEN_W * SCREEN_H * 3)
    if colour != (0, 0, 0):
        pixel = bytes(colour)
        for index in range(SCREEN_W * SCREEN_H):
            rgb[index * 3 : index * 3 + 3] = pixel
    return {"width": SCREEN_W, "height": SCREEN_H, "rgb": rgb}


def blit(
    dest: dict,
    src: dict,
    dx: int,
    dy: int,
    sx: int = 0,
    sy: int = 0,
    width: int | None = None,
    height: int | None = None,
    skip_index: int | None = None,
) -> None:
    width = src["width"] - sx if width is None else width
    height = src["height"] - sy if height is None else height
    indices = src.get("indices")
    for row in range(height):
        src_y = sy + row
        dest_y = dy + row
        if src_y < 0 or src_y >= src["height"] or dest_y < 0 or dest_y >= dest["height"]:
            continue
        for col in range(width):
            src_x = sx + col
            dest_x = dx + col
            if src_x < 0 or src_x >= src["width"] or dest_x < 0 or dest_x >= dest["width"]:
                continue
            src_i = src_y * src["width"] + src_x
            if skip_index is not None and indices is not None and indices[src_i] == skip_index:
                continue
            dest_i = (dest_y * dest["width"] + dest_x) * 3
            dest["rgb"][dest_i : dest_i + 3] = src["rgb"][src_i * 3 : src_i * 3 + 3]


def fill_rect(
    dest: dict,
    x: int,
    y: int,
    width: int,
    height: int,
    colour: tuple[int, int, int],
) -> None:
    pixel = bytes(colour)
    for row in range(height):
        dest_y = y + row
        if dest_y < 0 or dest_y >= dest["height"]:
            continue
        for col in range(width):
            dest_x = x + col
            if dest_x < 0 or dest_x >= dest["width"]:
                continue
            offset = (dest_y * dest["width"] + dest_x) * 3
            dest["rgb"][offset : offset + 3] = pixel


def tile_checker(dest: dict, tile: dict) -> None:
    for y in range(0, dest["height"], tile["height"]):
        for x in range(0, dest["width"], tile["width"]):
            blit(dest, tile, x, y)


def scale_nearest(src: dict, num: int, den: int) -> dict:
    width = src["width"] * num // den
    height = src["height"] * num // den
    rgb = bytearray(width * height * 3)
    src_indices = src.get("indices")
    indices = bytearray(width * height) if src_indices is not None else None
    for row in range(height):
        src_y = row * den // num
        for col in range(width):
            src_x = col * den // num
            src_i = src_y * src["width"] + src_x
            dest_i = row * width + col
            rgb[dest_i * 3 : dest_i * 3 + 3] = src["rgb"][src_i * 3 : src_i * 3 + 3]
            if indices is not None:
                indices[dest_i] = src_indices[src_i]
    scaled = {"width": width, "height": height, "rgb": bytes(rgb)}
    if indices is not None:
        scaled["indices"] = bytes(indices)
    return scaled


def crop_sheet(sheet: dict, x: int, y: int, width: int, height: int) -> dict:
    rgb = bytearray(width * height * 3)
    indices = bytearray(width * height)
    src_indices = sheet.get("indices")
    for row in range(height):
        for col in range(width):
            src_x = x + col
            src_y = y + row
            dest_i = row * width + col
            if (
                src_x < 0
                or src_y < 0
                or src_x >= sheet["width"]
                or src_y >= sheet["height"]
            ):
                continue
            src_i = src_y * sheet["width"] + src_x
            rgb[dest_i * 3 : dest_i * 3 + 3] = sheet["rgb"][src_i * 3 : src_i * 3 + 3]
            if src_indices is not None:
                indices[dest_i] = src_indices[src_i]
    cropped = {"width": width, "height": height, "rgb": bytes(rgb)}
    if src_indices is not None:
        cropped["indices"] = bytes(indices)
    return cropped


def load_assets(image: disc.DiscImage) -> dict:
    exe_image = exe.load_exe(EXE_PATH, image.read_file(EXE_PATH))
    pal1 = load_clut(exe_image.ram, CLUT_BANK + 32)
    pal6 = load_clut(exe_image.ram, CLUT_BANK + 6 * 32)
    pal8 = load_clut(exe_image.ram, CLUT_BANK + 8 * 32)
    checker_pal = load_clut(exe_image.ram, CHECKER_CLUT)
    street = bs.decode_rgb(image.read_file(STREET_PATH))
    room = bs.decode_rgb(image.read_file(ROOM_PATH))
    bust_sheet = bustup.decode(image.read_file(BUST_PATH))
    bust = bustup.crop(bust_sheet, 0, 0, 128, 160)
    mainrom = nbn.decode_4bpp(image.read_file(MAINROM_PATH), pal1)
    mainrom_checker = nbn.decode_4bpp(image.read_file(MAINROM_PATH), checker_pal)
    examine = nbn.decode_4bpp(image.read_file(EXAMINE_PATH), pal8)
    examine_ui = nbn.decode_4bpp(image.read_file(EXAMINE_PATH), pal1)
    examine_stats = nbn.decode_4bpp(image.read_file(EXAMINE_PATH), pal6)
    checker = crop_sheet(mainrom_checker, *CHECKER_TILE)
    return {
        "street": street,
        "room": room,
        "bust": bust,
        "mainrom": mainrom,
        "examine": examine,
        "examine_ui": examine_ui,
        "examine_stats": examine_stats,
        "checker": checker,
        "pal1": pal1,
        "pal6": pal6,
        "pal8": pal8,
        "checker_pal": checker_pal,
        "sources": {
            "street": STREET_PATH,
            "room": ROOM_PATH,
            "bust": BUST_PATH,
            "mainrom": MAINROM_PATH,
            "examine": EXAMINE_PATH,
            "exe": EXE_PATH,
            "clut_bank": f"{CLUT_BANK:#010x}",
            "checker_clut": f"{CHECKER_CLUT:#010x}",
        },
    }


def blit_glyph(dest: dict, sheet: dict, box: tuple[int, int], y: int, height: int, dx: int, dy: int) -> int:
    left, right = box
    width = right - left + 1
    blit(dest, sheet, dx, dy, left, y, width, height, skip_index=0)
    return width


def blit_date(dest: dict, examine: dict, year: str, month: str, day: str, weekday: str, x: int, y: int) -> None:
    cursor = y
    for char in year:
        blit_glyph(dest, examine, DIGIT_BOXES[int(char)], DIGIT_Y, DIGIT_H, x, cursor)
        cursor += DIGIT_H - 1
    blit_glyph(dest, examine, YEAR_BOX, WEEK_Y, WEEK_H, x, cursor)
    cursor += WEEK_H - 2
    for char in month:
        blit_glyph(dest, examine, DIGIT_BOXES[int(char)], DIGIT_Y, DIGIT_H, x, cursor)
        cursor += DIGIT_H - 1
    blit_glyph(dest, examine, MONTH_BOX, DIGIT_Y, DIGIT_H, x, cursor)
    cursor += DIGIT_H - 1
    for char in day:
        blit_glyph(dest, examine, DIGIT_BOXES[int(char)], DIGIT_Y, DIGIT_H, x, cursor)
        cursor += DIGIT_H - 1
    blit_glyph(dest, examine, DAY_BOX, WEEK_Y, WEEK_H, x, cursor)
    cursor += WEEK_H - 2
    # EXAMINE weekday row holds 火 through 日. A 月 glyph was not found there.
    if weekday in WEEK_BOXES:
        blit_glyph(dest, examine, WEEK_BOXES[weekday], WEEK_Y, WEEK_H, x, cursor)


def blit_number(dest: dict, examine: dict, value: str, x: int, y: int) -> None:
    cursor = x
    for char in value:
        width = blit_glyph(dest, examine, DIGIT_BOXES[int(char)], DIGIT_Y, DIGIT_H, cursor, y)
        cursor += width + 1


def tile_wood(dest: dict, wood: dict, x: int, y: int, width: int, height: int) -> None:
    for row in range(0, height, wood["height"]):
        for col in range(0, width, wood["width"]):
            blit(
                dest,
                wood,
                x + col,
                y + row,
                0,
                0,
                min(wood["width"], width - col),
                min(wood["height"], height - row),
            )


def draw_box(dest: dict, examine: dict, pal8: list[tuple[int, int, int]], x: int, y: int, width: int, height: int) -> None:
    wood = crop_sheet(examine, *WOOD_TILE)
    tile_wood(dest, wood, x, y, width, height)
    fill_rect(dest, x + 6, y + 6, width - 12, height - 12, pal8[15])


def draw_date_plate(dest: dict, examine: dict, pal8: list[tuple[int, int, int]], x: int, y: int, height: int) -> None:
    wood = crop_sheet(examine, *WOOD_TILE)
    tile_wood(dest, wood, x, y, 24, height)
    fill_rect(dest, x + 3, y + 3, 18, height - 6, pal8[12])


def compose_dialogue(assets: dict) -> dict:
    screen = blank_screen()
    tile_checker(screen, assets["checker"])
    blit(screen, assets["street"], 0, 0)
    bust = scale_nearest(assets["bust"], 5, 4)
    blit(screen, bust, (SCREEN_W - bust["width"]) // 2, 0, skip_index=0)
    draw_date_plate(screen, assets["examine"], assets["pal8"], 292, 4, 152)
    blit_date(screen, assets["examine"], "95", "4", "12", "water", 300, 10)
    draw_box(screen, assets["examine"], assets["pal8"], 12, 184, 296, 52)
    screen["kind"] = "dialogue"
    screen["date"] = "95-04-12"
    screen["sources"] = assets["sources"]
    return screen


def compose_hub(
    assets: dict,
    year: str = "95",
    month: str = "4",
    day: str = "4",
    weekday: str = "fire",
    shown_stats: list[int] | None = None,
) -> dict:
    screen = blank_screen()
    tile_checker(screen, assets["checker"])
    pal8 = assets["pal8"]
    draw_box(screen, assets["examine"], pal8, 8, 4, 276, 58)
    stats = assets["examine_stats"]
    values = shown_stats
    if values is None:
        values = [int(value) for _label, value in STAT_LABELS]
    for index, (label, _placeholder) in enumerate(STAT_LABELS):
        col = index % 3
        row = index // 3
        lx, ly, lw, lh = label
        blit(screen, stats, 16 + col * 88, 10 + row * 16, lx, ly, lw, min(lh, 12), skip_index=0)
        blit_number(screen, stats, f"{values[index]:03d}", 36 + col * 88, 10 + row * 16)
    # Day bedroom window from the dump. Night lighting is not Confirmed.
    room_x, room_y, room_w, room_h = ROOM_CROP
    blit(screen, assets["room"], 86, 66, room_x, room_y, room_w, 104)
    icons = assets["examine_ui"]
    for index, (sx, sy, sw, sh) in enumerate(HUB_ICONS):
        col = index % 3
        row = index // 3
        blit(screen, icons, 10 + col * 22, 70 + row * 20, sx, sy, sw, sh, skip_index=0)
    draw_date_plate(screen, assets["examine"], pal8, 292, 66, 104)
    blit_date(screen, assets["examine"], year, month, day, weekday, 300, 70)
    draw_box(screen, assets["examine"], pal8, 12, 176, 296, 56)
    screen["kind"] = "hub"
    screen["date"] = f"{year}-{int(month):02d}-{int(day):02d}"
    screen["weekday"] = weekday
    screen["weekday_glyph"] = "found" if weekday in WEEK_BOXES else "not_confirmed"
    screen["sources"] = assets["sources"]
    screen["night_bedroom"] = "not_confirmed"
    return screen


def load_dialogue(image: disc.DiscImage) -> dict:
    assets = load_assets(image)
    screen = compose_dialogue(assets)
    return {
        "kind": "dialogue",
        "width": screen["width"],
        "height": screen["height"],
        "rgb": bytes(screen["rgb"]),
        "sources": assets["sources"],
        "date": screen["date"],
        "street": f"{assets['street']['width']}x{assets['street']['height']}",
        "bust": f"{assets['bust']['width']}x{assets['bust']['height']}",
    }


def hub_graphics(assets: dict, game: dict | None = None) -> dict:
    if game is None:
        screen = compose_hub(assets)
    else:
        date = game["date"]
        screen = compose_hub(
            assets,
            year=f"{date['year']:02d}",
            month=str(date["month"]),
            day=str(date["day"]),
            weekday=calendar_mod.weekday_key(date["weekday"]),
            shown_stats=game["shown"],
        )
    return {
        "kind": "hub",
        "width": screen["width"],
        "height": screen["height"],
        "rgb": bytes(screen["rgb"]),
        "sources": assets["sources"],
        "date": screen["date"],
        "weekday": screen["weekday"],
        "weekday_glyph": screen["weekday_glyph"],
        "room": f"{assets['room']['width']}x{assets['room']['height']}",
        "night_bedroom": "not_confirmed",
    }


def load_hub(image: disc.DiscImage, game: dict | None = None) -> dict:
    assets = load_assets(image)
    return hub_graphics(assets, game)
