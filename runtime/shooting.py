"""Rev 4 shooting gallery from EN_NICHI.EXN.

Confirmed on the local Rev 4 dump: outside year 95 `0x80132000` runs the
shooting gallery at `0x80136C90`, which loads `SHATEKI.BIN`. `0x801376A4`
gives five shots. The power bar sets how fast each shot travels, and
`0x80138334` checks where it lands. `0x80139014` moves three lanes of
prizes. `DATE.EXN` `0x8013A62C` pays the partner for the result.
"""
from __future__ import annotations

import festival

OVERLAY_PATH = "/CDROM/EXEDIR/EN_NICHI.EXN"
MAIN = 0x80132000
PLAY_CALL = 0x0C04DB24  # jal 0x80136C90
FRAMES = 0x8013A008
XS = 0x8013A034
YS = 0x8013A060
BOUNDS = 0x8013A0A4
CHECKS = 0x8013A0BC
PRIZES = 0x8013A140
GIRL_PRIZES = 0x8013A1C0
SHOTS = 5
MISS = 255
CURSOR_SPEED = 3
LANES = ((0x10000, 1, -0x60, -0x48), (-0xE000, 3, 0x60, -0x20), (0xC000, 1, -0x60, 8))

# Hit boxes (left, top, right, bottom) of each check in the `CHECKS` table.
BOXES = {
    0x80138510: ((-8, -16, 8, 16), (-16, 0, -8, 16)),
    0x801385FC: ((-16, 0, 16, 16), (-8, -16, 8, 0)),
    0x801386E8: ((-8, 0, 8, 16),),
    0x8013877C: ((-16, 8, 16, 16), (-8, 0, 8, 8)),
    0x8013886C: ((-16, 8, 16, 16), (-8, 0, 16, 8)),
    0x8013895C: ((-8, -16, 8, 16), (-16, -8, 16, 8)),
    0x80138A50: ((-16, -8, 16, 16), (-16, -16, 8, -8)),
    0x80138B44: ((-16, 0, 16, 16),),
    0x80138BD8: ((-16, -8, 16, 8), (-8, 8, 8, 16)),
    0x80138CC8: ((-8, -16, 8, 16),),
    0x80138D60: ((-8, -8, 8, 16),),
    0x80138DF8: ((-8, -8, 16, 16), (-16, 0, -8, 16)),
    0x80138EE4: ((-32, -32, 32, 32),),
    0x80138F7C: ((-16, -32, 16, 32),),
}

DATE_BASE = 0x80198000
# DATE.EXN `0x8013E7B0`: each girl's bank and the stores of its festival tables.
DATE_BANKS = (
    ("FU", 0x80141050, 0x80141200),
    ("KI", 0x80141564, 0x80141704),
    ("HI", 0x80141A48, 0x80141BE8),
    ("KA", 0x80141F2C, 0x801420CC),
    ("NI", 0x80142410, 0x801425C0),
    ("KO", 0x80142924, 0x80142AD4),
    ("KY", 0x80142E38, 0x80142FE8),
    ("KG", 0x8014334C, 0x801434FC),
    ("AS", 0x80143860, 0x80143A10),
    ("MI", 0x80143D74, 0x80143F14),
    ("SA", 0x80144258, 0x80144408),
)
SHORT_DATE = (2, 5, 8, 10)
RESULTS = {1: "all_hit", 3: "favourite", 4: "mixed"}


def stored_address(date: festival.Blob, store: int) -> int:
    high, low = date.u32(store - 12), date.u32(store - 8)
    if high >> 26 != 0x0F or low >> 26 != 0x0D:
        raise festival.FestivalError("festival dialogue is missing from DATE.EXN")
    return (high & 0xFFFF) << 16 | low & 0xFFFF


def date_bank(image, girl: int) -> festival.Bank:
    date = festival.load_overlay(image, "DATE")
    name, groups, kinds = DATE_BANKS[girl]
    return festival.Bank(
        image, f"/CDROM/SERIFU/DATE_{name}.BIN",
        stored_address(date, groups), stored_address(date, kinds), DATE_BASE,
    )


def grade(hits: list[int], girl: int) -> int:
    """Rev 4 `0x80137BA4`. Results 0 and 2 are never stored."""
    favourite = 16 if girl == 2 else girl + 20
    if all(hit == favourite for hit in hits):
        return 3
    if all(hit < 33 for hit in hits):
        return 1
    return 4


def flight(power: int) -> int:
    return -(-(4096 - 1024) // (power * 8))


class Target:
    def __init__(self, kind: int, x: int, y: int):
        self.kind, self.x, self.y, self.hit = kind, x << 16, y, False

    @property
    def sx(self) -> int:
        return self.x >> 16


class Shot:
    def __init__(self, x: int):
        self.x, self.y = x, -88
        self.state = self.power = self.wait = 0
        self.scale = 4096
        self.hit = MISS


class Shooting:
    title = "Shooting gallery"
    controls = "Arrows aim. C or Space fires. A longer power bar sends the shot faster."
    width, height = 320, 240

    def __init__(self, ctx: festival.Context):
        self.ctx = ctx
        overlay = festival.load_overlay(ctx.image, "EN_NICHI")
        if overlay.u32(MAIN + 0x28) != PLAY_CALL:
            raise festival.FestivalError("shooting gallery is missing from EN_NICHI.EXN")
        self.girl = ctx.partner
        if not 0 <= self.girl < len(DATE_BANKS):
            raise festival.FestivalError("--partner must be a girl from 0 to 10")
        frames = overlay.table("h", FRAMES, 22)
        xs = overlay.table("h", XS, 22)
        ys = overlay.table("h", YS, 22)
        self.shots = [Shot(xs[2 + i]) for i in range(SHOTS)]
        self.targets = [Target(frames[9 + i], xs[9 + i], ys[9 + i]) for i in range(12)]
        self.bounds = overlay.table("h", BOUNDS, 12)
        try:
            self.boxes = [BOXES[check] for check in overlay.table("I", CHECKS, 33)]
        except KeyError as exc:
            raise festival.FestivalError("unknown shooting target check") from exc
        self.prizes = overlay.table("h", PRIZES, 64)
        self.girl_prizes = overlay.table("h", GIRL_PRIZES, 13)
        self.pool = [girl for girl in range(11) if ctx.eligible(girl)]
        if len(ctx.girls) > 11 and ctx.eligible(11):
            self.pool.append(11)
        if not self.pool:
            self.pool = [self.girl]
        self.x = self.y = 0
        self.bar = 0
        self.left = SHOTS
        self.held = 0
        self.frame = 0
        self.finished = False
        self.bank = date_bank(ctx.image, self.girl)
        self.group = 4 if self.girl in SHORT_DATE else 6
        ctx.speaker = self.girl
        ctx.say(self.bank, self.group)

    @property
    def power(self) -> int:
        return (self.bar >> 4) + 1

    def tick(self, pad: int) -> None:
        if self.finished:
            return
        self.frame += 1
        pressed = pad & ~self.held
        self.held = pad
        if not pad & 0xF:
            dy = pad & 0x5000
            if dy == festival.PAD_UP:
                self.y -= CURSOR_SPEED
            elif dy == festival.PAD_DOWN:
                self.y += CURSOR_SPEED
            dx = pad & 0xA000
            if dx == festival.PAD_RIGHT:
                self.x += CURSOR_SPEED
            elif dx == festival.PAD_LEFT:
                self.x -= CURSOR_SPEED
        self.x = max(-150, min(140, self.x))
        self.y = max(-100, min(100, self.y))
        if pressed & festival.PAD_CIRCLE and self.left:
            self.left -= 1
            shot = self.shots[self.left]
            shot.state, shot.power, shot.x, shot.y = 1, self.power, self.x, self.y
        self.bar += 4
        if self.bar >= 113:
            self.bar = 0
        for shot in self.shots:
            if shot.state == 1:
                shot.scale -= shot.power * 8
                if shot.scale < 1025:
                    shot.hit = self.land(shot.x, shot.y)
                    shot.scale = 4096
                    shot.state = 2
            if shot.state == 2:
                shot.wait += 1
                if shot.wait >= 61:
                    shot.state = 0
        self.move_lanes()
        if not self.left and not any(shot.state for shot in self.shots):
            self.finish()

    def blocked(self, x: int, y: int) -> bool:
        return any(
            y < -120 + i * 8 and (x < -limit or limit < self.shots[0].x)
            for i, limit in enumerate(self.bounds)
        )

    def covers(self, kind: int, tx: int, ty: int, x: int, y: int) -> bool:
        return any(tx + l <= x <= tx + r and ty + t <= y <= ty + b for l, t, r, b in self.boxes[kind])

    def land(self, x: int, y: int) -> int:
        if self.blocked(x, y):
            return MISS
        for target in reversed(self.targets):
            if not target.hit and self.covers(target.kind, target.sx, target.y, x, y):
                target.hit = True
                return target.kind
        return MISS

    def move_lanes(self) -> None:
        for i in range(32, 48):
            self.prizes[i] = self.girl_prizes[self.pool[self.ctx.rand() % len(self.pool)]]
        for lane, (speed, ahead, gap, top) in enumerate(LANES):
            row = self.targets[lane * 4 : lane * 4 + 4]
            for i, target in enumerate(row):
                target.x += speed
                gone = target.sx < -192 if speed < 0 else target.sx > 192
                if not gone:
                    continue
                pick = self.ctx.rand() & 0x3F
                target.x = ((row[(i + ahead) % 4].sx + gap) << 16) | (target.x & 0xFFFF)
                target.kind = self.prizes[pick]
                target.y = top + 16 if pick & 1 and pick < 32 else top
                target.hit = False

    def finish(self) -> None:
        self.finished = True
        result = grade([shot.hit for shot in self.shots], self.girl)
        record = self.ctx.girls[self.girl]
        if result == 1:
            record["field_1c2"] = min(128, record["field_1c2"] + 1)
        elif result == 3:
            record["field_1be"] = min(128, record["field_1be"] + 5)
        self.ctx.say(self.bank, self.group + 1 + result)

    def autopilot(self) -> int:
        """Headless player: lead a moving prize and fire at full power."""
        if not self.left or self.held & festival.PAD_CIRCLE:
            return 0
        delay = flight(7) - 1
        best = None
        for index, target in enumerate(self.targets):
            if target.hit:
                continue
            speed = LANES[index // 4][0]
            x = (target.x + speed * delay) >> 16
            l, t, r, b = self.boxes[target.kind][0]
            x += (l + r) // 2
            y = target.y + (t + b) // 2
            if not (-140 <= x <= 130 and -100 <= y <= 100):
                continue
            if any(s.state == 1 and abs(s.y - y) < 40 and abs(s.x - x) < 60 for s in self.shots):
                continue
            cost = abs(x - self.x) + abs(y - self.y)
            if best is None or cost < best[0]:
                best = (cost, x, y)
        if best is None:
            return festival.PAD_CIRCLE if self.frame > 3000 else 0
        _, x, y = best
        pad = 0
        if x - self.x > 1:
            pad |= festival.PAD_RIGHT
        elif self.x - x > 1:
            pad |= festival.PAD_LEFT
        if y - self.y > 1:
            pad |= festival.PAD_DOWN
        elif self.y - y > 1:
            pad |= festival.PAD_UP
        if not pad and self.power == 7:
            pad = festival.PAD_CIRCLE
        return pad

    def status(self) -> str:
        hits = sum(shot.hit != MISS for shot in self.shots)
        text = f"Shots left {self.left}  hits {hits}  power {self.power}/7"
        if self.finished:
            text += "  " + RESULTS[grade([s.hit for s in self.shots], self.girl)].replace("_", " ")
        return text

    def sprites(self) -> list[tuple]:
        out = []
        for target in self.targets:
            l, t, r, b = self.boxes[target.kind][0]
            colour = "#404858" if target.hit else "#e0b040" if target.kind < 16 else (
                "#70b070" if target.kind < 20 else "#e070a0")
            out.append((target.sx + 160 + (l + r) // 2, target.y + 120 + (t + b) // 2, (r - l) // 2, colour))
        for shot in self.shots:
            if shot.state == 1:
                out.append((shot.x + 160, shot.y + 120, max(2, shot.scale // 512), "#ffffff"))
        for i in range(self.bar // 8):
            out.append((192 + i * 8, 208, 4, "#c040ff"))
        out.append((self.x + 160, self.y + 120, 3, "#ff3030"))
        return out

    def result(self) -> dict:
        hits = [shot.hit for shot in self.shots]
        prizes = ",".join(str(hit) for hit in hits if hit != MISS)
        return self.ctx.result(
            girl=self.girl, hits=sum(hit != MISS for hit in hits), prizes=prizes or "none",
            outcome=RESULTS[grade(hits, self.girl)],
        )


def play(ctx: festival.Context) -> dict:
    return festival.run(ctx, Shooting(ctx))
