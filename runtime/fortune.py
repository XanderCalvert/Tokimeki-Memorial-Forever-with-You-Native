"""Rev 4 compatibility fortune from BUNKASAI.EXN.

Confirmed on the local Rev 4 dump: `0x8015AF90` loads `URANAI.BIN` and
asks which eligible girl to pair with the player when there is no
companion. It shows both names and blood types, then `0x8015B82C` reads
the result from the blood table at `0x80160B50`. Girl blood types and
clubs come from `NAME_ENT.EXN` `0x80138F60`.
"""
from __future__ import annotations

import festival
import player

OVERLAY_PATH = "/CDROM/EXEDIR/BUNKASAI.EXN"
BANK_PATH = "/CDROM/BUNKA/URANAI.BIN"
GROUPS = 0x801E81CC
KINDS = 0x801E8204
LOOP = 0x8015AF90
LOOP_ENTRY = 0x8016082C
GIVEN_NAMES = 0x80160AE0
GIRL_BLOOD_LABELS = 0x80160B10
BLOOD_LABELS = 0x80160B3C
RESULTS = 0x80160B50
TITLE = 0x8016044C
BLOOD_WORD = 0x8016046C
SCIENCE = 3
GIRL_BLOOD = (None, 1, 1, 2, 1, 2, 1, 0, 2, 1, 0, 1, 3)
FIXED_CLUBS = {5: 8, 6: 9, 7: 11, 8: 11, 9: 11, 10: 10, 11: 11}
RESULT_NAMES = ("good", "normal", "bad", "special")


def girl_blood(ctx: festival.Context, girl: int) -> int:
    if girl == 0:
        return player.BLOOD_TYPES[ctx.profile["shiori_blood"]]
    return GIRL_BLOOD[girl]


def girl_clubs(ctx: festival.Context) -> dict[int, int]:
    month, day = ctx.profile["shiori_birthday"]
    first = (day * 3 + month) % 11
    clubs = {0: first, **FIXED_CLUBS}
    for girl in range(1, 5):
        low = (girl - 1) * 2
        if first == low:
            clubs[girl] = low + 1
        elif first == low + 1:
            clubs[girl] = low
        else:
            clubs[girl] = low + (ctx.rand() & 1)
    return clubs


def compatibility(overlay: festival.Blob, ctx: festival.Context, clubs: dict[int, int], girl: int) -> int:
    if girl == 2 and clubs[2] == SCIENCE and ctx.club_index != SCIENCE:
        return 3
    mine = player.BLOOD_TYPES[ctx.profile["blood"]]
    return overlay.u32(RESULTS + (girl_blood(ctx, girl) * 4 + mine) * 4)


def play(ctx: festival.Context) -> dict:
    overlay = festival.load_overlay(ctx.image, "BUNKASAI")
    if overlay.u32(LOOP_ENTRY) != LOOP:
        raise festival.FestivalError("fortune loop is missing from BUNKASAI.EXN")
    bank = festival.Bank(ctx.image, BANK_PATH, GROUPS, KINDS)
    clubs = girl_clubs(ctx)
    girl = ctx.event
    if girl is not None and not 0 <= girl <= 11:
        raise festival.FestivalError("fortune companion must be girl 0 to 11")
    hostile = any(ctx.relation(g) == 4 and clubs[g] == SCIENCE for g in (0, 2))
    if girl is None or (ctx.club_index != SCIENCE and hostile):
        ctx.say(bank, 0)
        options = [g for g in range(11) if ctx.eligible(g)]
        if not options:
            raise festival.FestivalError("fortune needs an eligible girl from 0 to 10")
        labels = [festival.resolve(ctx.exe, ctx.exe.u32(festival.GIRL_NAMES + g * 4), ctx.dictionary)["text"]
                  for g in options]
        girl = ctx.pick(options, labels)
    ctx.speaker = girl
    ctx.say(bank, 1)
    ctx.label(overlay, TITLE)
    surname = ctx.label(ctx.exe, ctx.exe.u32(festival.GIRL_NAMES + (0 if girl == 11 else girl) * 4))
    given = ctx.label(overlay, overlay.u32(GIVEN_NAMES + girl * 4))
    ctx.label(overlay, BLOOD_WORD)
    if girl in (0, 11):
        ctx.label(overlay, overlay.u32(BLOOD_LABELS + girl_blood(ctx, 0) * 4))
    else:
        ctx.label(overlay, overlay.u32(GIRL_BLOOD_LABELS + girl * 4))
    mine = player.BLOOD_TYPES[ctx.profile["blood"]]
    ctx.label(overlay, overlay.u32(BLOOD_LABELS + mine * 4))
    ctx.say(bank, 2)
    result = compatibility(overlay, ctx, clubs, girl)
    ctx.say(bank, result + 3)
    return ctx.result(
        girl=girl,
        name=surname["text"] + " " + given["text"],
        player=ctx.profile["surname"] + " " + ctx.profile["given_name"],
        compatibility=RESULT_NAMES[result],
    )
