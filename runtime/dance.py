"""Rev 4 folk-dance loop from TAIIKU.EXN.

Confirmed on the local Rev 4 dump: the loop at `0x80132000` steps through
43 substates in the table at `0x80148C10`. It gathers eligible girls 0-10
and ends at once when fewer than three are eligible. Otherwise girl 0 and
two other eligible girls are shuffled into an order at `0x801491C0`.
`F_DANCE.BIN` loads at `0x801E8000`, with groups at `0x801E8564` and kinds
at `0x801E8694`. Substates 7-9 play groups 0, 1, and 2 in turn. Each girl
speaks group `girl * 3 + 5` for relation 0-1, `+ 6` for 2-3, and `+ 7`
for 4. The third girl skips her line for group 4 when her field `0x1C6`
is 76 or more or her relation is 4. All three girls gain `0x1C2` +1.
"""
from __future__ import annotations

import festival

OVERLAY_PATH = "/CDROM/EXEDIR/TAIIKU.EXN"
BANK_PATH = "/CDROM/TAIIKU/F_DANCE.BIN"
GROUPS = 0x801E8564
KINDS = 0x801E8694
STATE_TABLE = 0x80148C10
FIRST_STATE = 0x80132080
GIRL_COUNT = 11
PARTNERS = 3
SPOILED = 76
RELATION_OFFSET = (5, 5, 6, 6, 7)


def pick_order(ctx: festival.Context) -> list[int] | None:
    ready = [girl for girl in range(GIRL_COUNT) if ctx.eligible(girl)]
    if len(ready) < PARTNERS:
        return None

    def roll() -> int:
        return ready[ctx.rand() % len(ready)]

    first, second = roll(), roll()
    while first == 0:
        first = roll()
    while second in (first, 0):
        second = roll()
    order = [0, first, second]
    for _ in range(ctx.rand() & 0x1F):
        i, j = ctx.rand() % 3, ctx.rand() % 3
        order[i], order[j] = order[j], order[i]
    return order


def girl_group(ctx: festival.Context, girl: int) -> int:
    return girl * 3 + RELATION_OFFSET[ctx.relation(girl)]


def play(ctx: festival.Context) -> dict:
    overlay = festival.load_overlay(ctx.image, "TAIIKU")
    if overlay.u32(STATE_TABLE) != FIRST_STATE:
        raise festival.FestivalError("folk-dance state table is missing from TAIIKU.EXN")
    bank = festival.Bank(ctx.image, BANK_PATH, GROUPS, KINDS)
    order = pick_order(ctx)
    if order is None:
        return ctx.result(skipped=True, girls="")

    ctx.speaker = order[0]
    for group in (0, 1, 2):
        ctx.say(bank, group)
    ctx.say(bank, girl_group(ctx, order[0]))
    for girl in order[1:]:
        ctx.say(bank, 1)
        ctx.speaker = girl
        ctx.say(bank, 2)
        if girl == order[1]:
            ctx.say(bank, girl_group(ctx, girl))
    last = order[2]
    spoiled = ctx.girls[last]["field_1c6"] >= SPOILED or ctx.relation(last) == 4
    if spoiled:
        ctx.say(bank, 4)
    else:
        ctx.say(bank, girl_group(ctx, last))
        ctx.say(bank, 3)
    for girl in order:
        ctx.girls[girl]["field_1c2"] += 1
    return ctx.result(skipped=False, girls=",".join(map(str, order)), spoiled=spoiled)
