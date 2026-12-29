"""Rev 4 goldfish scooping from EN_NICHI.EXN.

Confirmed on the local Rev 4 dump: in year 95 `0x80132000` runs the
goldfish loop at `0x801320C0`, which loads `KINGYO.BIN`. Holding Circle
dips the scoop and letting go lifts it. Each dip and each catch wears the
scoop at `0x8013352C` and `0x80133708`, and wear of 80 tears it. Ten fish
slots swim and flee the dipped scoop. `0x80136420` shows the catch.
"""
from __future__ import annotations

import festival
import tama

OVERLAY_PATH = "/CDROM/EXEDIR/EN_NICHI.EXN"
MAIN = 0x80132000
PLAY_CALL = 0x0C04C830  # jal 0x801320C0
ONE = 0x10000
SLOTS = 10
RARE = 4
TEAR = 80
SPEEDS = tuple(0xC000 + i * 0x3000 for i in range(9))
FLEE = {64: 256, 65: 512, 128: -256, 129: -512}


class Fish:
    def __init__(self):
        self.kind = self.shy = self.pace = 0
        self.x = self.y = self.angle = self.speed = self.timer = self.level = self.mode = 0

    @property
    def sx(self) -> int:
        return self.x >> 16

    @property
    def sy(self) -> int:
        return self.y >> 16


def cmod(value: int, denom: int) -> int:
    rest = abs(value) % denom
    return -rest if value < 0 else rest


class Goldfish:
    title = "Goldfish scooping"
    controls = "Arrows move the scoop. Hold C or Space to dip it and let go to lift. Hold X to move faster."
    width, height = 320, 240

    def __init__(self, ctx: festival.Context):
        self.ctx = ctx
        overlay = festival.load_overlay(ctx.image, "EN_NICHI")
        if overlay.u32(MAIN + 0x18) != PLAY_CALL:
            raise festival.FestivalError("goldfish loop is missing from EN_NICHI.EXN")
        self.sine = tama.load_rsin_table(ctx.image)
        self.fish = [Fish() for _ in range(SLOTS)]
        self.x = self.y = 0
        self.wear = 0
        self.step = 0
        self.timer = 0
        self.caught = 0
        self.rare = 0
        self.dipped = False
        self.frame = 0
        self.finished = False
        for mode in range(SLOTS):
            self.spawn(mode == 1)

    @property
    def sx(self) -> int:
        return self.x >> 16

    @property
    def sy(self) -> int:
        return self.y >> 16

    def roll(self, n: int = 100) -> int:
        return self.ctx.rand() % n

    def dist(self, fish: Fish) -> int:
        dx, dy = fish.sx - self.sx, fish.sy - self.sy
        return dx * dx + dy * dy

    def spawn(self, edge: bool) -> None:
        common = sum(1 for f in self.fish if 1 <= f.kind <= 3)
        rare = sum(1 for f in self.fish if f.kind == RARE)
        for fish in self.fish:
            if fish.kind or common * 10 >= self.roll():
                continue
            if rare == 0 and self.roll() >= 61:
                fish.kind = RARE
                rare += 1
            else:
                fish.kind = self.roll(3) + 1
                common += 1
            fish.shy = self.tier()
            fish.pace = self.tier()
            if fish.kind == RARE:
                fish.shy = 0
            if edge:
                side = self.roll(4)
                if side == 0:
                    x, y, angle = self.roll(320) - 160, -150, self.roll(1024) + 512
                elif side == 1:
                    x, y, angle = 190, self.roll(240) - 120, self.roll(1024) + 1536
                elif side == 2:
                    x, y, angle = self.roll(320) - 160, 150, self.roll(1024) + 2560
                else:
                    x, y, angle = -190, self.roll(240) - 120, self.roll(1024) + 3584
            else:
                x, y, angle = self.roll(320) - 160, self.roll(240) - 120, self.roll(4096)
            fish.x = (x << 16) | (fish.x & 0xFFFF)
            fish.y = (y << 16) | (fish.y & 0xFFFF)
            fish.angle = angle & 0xFFF
            fish.timer = 1

    def tier(self) -> int:
        m = self.roll()
        return 0 if m < 20 else 1 if m < 60 else 2

    def tick(self, pad: int) -> None:
        if self.finished:
            return
        self.frame += 1
        (self.press, self.release, self.lift, self.torn)[self.step](pad)
        for fish in self.fish:
            if not (-192 <= fish.sx <= 192 and -152 <= fish.sy <= 152):
                fish.kind = 0
        self.spawn(True)
        for fish in self.fish:
            if fish.kind & 0x80:
                continue
            if self.dipped and fish.shy:
                self.react(fish)
            else:
                self.choose(fish)
            self.move(fish)

    def steer(self, pad: int) -> None:
        step = 3 if pad & festival.PAD_CROSS else 2
        keys = pad & ~0x60
        straight = step << 16
        slant = step * 46341
        moves = {
            0x1000: (0, -straight), 0x2000: (straight, 0), 0x4000: (0, straight), 0x8000: (-straight, 0),
            0x3000: (slant, -slant), 0x6000: (slant, slant), 0xC000: (-slant, slant), 0x9000: (-slant, -slant),
        }
        dx, dy = moves.get(keys, (0, 0))
        self.x += dx
        self.y += dy
        if self.sx < -143:
            self.x = (-144 << 16) | (self.x & 0xFFFF)
        elif self.sx > 143:
            self.x = (144 << 16) | (self.x & 0xFFFF)
        if self.sy < -103:
            self.y = (-104 << 16) | (self.y & 0xFFFF)
        elif self.sy > 103:
            self.y = (104 << 16) | (self.y & 0xFFFF)

    def near(self) -> list[int]:
        reach = min(self.caught // 2 + 5, 10) ** 2
        out = []
        for fish in self.fish:
            d = self.dist(fish)
            out.append(0 if not fish.kind else 2 if d < reach else 1 if d < 256 else 0)
        return out

    def press(self, pad: int) -> None:
        self.steer(pad)
        self.timer += 1
        if not pad & festival.PAD_CIRCLE or self.timer < 4:
            return
        self.step, self.timer, self.dipped = 1, 0, True
        self.wear += 2
        for level in self.near():
            self.wear += (0, 16, 32)[level]
        if self.wear >= TEAR:
            self.wear = 100

    def release(self, pad: int) -> None:
        self.steer(pad)
        self.timer += 1
        if self.timer >= 25:
            self.wear += 1
            self.timer = 0
            if self.wear >= TEAR:
                self.step = 3
                return
        if pad & festival.PAD_CIRCLE or self.timer < 4:
            return
        self.step, self.timer, self.dipped = 0, 0, False
        for fish, level in zip(self.fish, self.near()):
            if not level:
                continue
            self.step = 2
            if fish.kind == RARE:
                self.rare += 1
                if level == 2:
                    self.wear += 80
            else:
                self.caught += 1
                if level == 2:
                    self.wear += 16
            fish.kind |= 0x80

    def lift(self, pad: int) -> None:
        self.timer += 1
        if self.wear >= TEAR and self.timer >= 30:
            for fish in self.fish:
                if fish.kind & 0x80:
                    fish.kind &= 0x7F
                    if fish.kind == RARE:
                        self.rare -= 1
                    else:
                        self.caught -= 1
            self.step = 3
            return
        if self.timer >= 60:
            self.step, self.timer = 0, 0
            for fish in self.fish:
                if fish.kind & 0x80:
                    fish.kind = 0

    def torn(self, pad: int) -> None:
        self.timer += 1
        self.steer(pad)
        self.dipped = bool(pad & festival.PAD_CIRCLE)
        if self.timer >= 180:
            self.dipped = False
            self.finished = True

    def choose(self, fish: Fish) -> None:
        if fish.timer > 0:
            return
        r = self.roll()
        if fish.pace == 0:
            fish.level = 0 if r < 80 else 1
        elif fish.pace == 1:
            fish.level = 0 if r < 10 else 1 if r < 90 else 2
        else:
            fish.level = 1 if r < 20 else 2
        r = self.roll()
        mode = fish.mode
        if mode in (0, 1):
            mode = 0 if r < 25 else 1 if r < 40 else 16 if r < 70 else 32
        elif mode & 0x50:
            mode = 0 if r < 40 else 1 if r < 80 else 32
        elif mode & 0xA0:
            mode = 0 if r < 40 else 1 if r < 80 else 16
        if mode & 0x30:
            r = self.roll()
            mode |= 1 if r < 33 else 2 if r < 66 else 4
        fish.mode = mode
        if mode in (0, 1):
            fish.timer = self.roll(25) + 40
            if fish.level >= 4:
                fish.timer //= 4
        elif mode & 1:
            fish.timer = 25
        elif mode & 2:
            fish.timer = 50
        elif mode & 4:
            fish.timer = 100

    def dash(self, fish: Fish) -> None:
        fish.level = fish.pace * 2 + 4
        fish.timer = self.roll(15) + 30
        fish.mode = self.ctx.rand() & 1

    def react(self, fish: Fish) -> None:
        if fish.mode & 0xC0 and fish.timer <= 0:
            self.dash(fish)
        d = self.dist(fish)
        side = self.side(fish)
        if fish.level < 3:
            sharp = fish.shy == 2
            if side == 0 and d < (3844 if sharp else 2116):
                self.dash(fish)
                if d > 400:
                    fish.timer = 4 if sharp else 8
                    fish.mode = (64 if self.ctx.rand() & 1 else 128) + sharp
            elif side in (1, 2) and d < (2116 if sharp else 900):
                fish.mode = (128 if side == 1 else 64) + sharp
                fish.level = fish.pace * 2 + 4
                fish.timer = 1 + (self.ctx.rand() & 1)
            elif side == 3 and d < (900 if sharp else 196):
                fish.mode = self.ctx.rand() & 1
                fish.level = fish.pace * 2 + 4
                fish.timer = self.roll(15) + 30
        self.choose(fish)

    def side(self, fish: Fish) -> int:
        dx, dy = self.sx - fish.sx, self.sy - fish.sy
        octant = ((fish.angle + 256) // 512) % 8
        ahead, across = (
            (dy < dx, dy <= -dx),
            (dx > 0, dy <= 0),
            (-dx < dy, dx >= dy),
            (dy > 0, dx >= 0),
            (dx < dy, dy >= -dx),
            (dx < 0, dy >= 0),
            (dy < -dx, dy >= dx),
            (dy < 0, dx <= 0),
        )[octant]
        return (0 if ahead else 1) + (2 if across else 0)

    def move(self, fish: Fish) -> None:
        fish.timer -= 1
        if fish.kind == RARE:
            fish.x += (tama.rsin(self.sine, fish.angle + 1024) << 15) >> 12
            fish.y += (tama.rsin(self.sine, fish.angle) << 15) >> 12
            return
        fish.speed = SPEEDS[fish.level]
        if fish.mode == 1:
            m = cmod(fish.timer, 40)
            if m < 10:
                fish.angle += 30
            elif 20 <= m < 30:
                fish.angle -= 30
        if fish.mode & 0x10:
            fish.angle += 20
        if fish.mode & 0x20:
            fish.angle -= 20
        if fish.mode in FLEE:
            fish.speed = 0xC000
            fish.angle += FLEE[fish.mode]
        fish.angle &= 0xFFF
        fish.x += (fish.speed * tama.rsin(self.sine, fish.angle + 1024)) >> 12
        fish.y += (fish.speed * tama.rsin(self.sine, fish.angle)) >> 12

    def autopilot(self) -> int:
        """Headless player: dip beside a fish and lift once it is over the scoop."""
        fish = [f for f in self.fish if 1 <= f.kind <= 3 and abs(f.sx) < 140 and abs(f.sy) < 100]
        if not fish:
            return festival.PAD_CIRCLE if self.step == 1 and self.timer < 6 else 0
        target = min(fish, key=self.dist)
        dx, dy = target.sx - self.sx, target.sy - self.sy
        pad = 0
        if dx > 2:
            pad |= festival.PAD_RIGHT
        elif dx < -2:
            pad |= festival.PAD_LEFT
        if dy > 2:
            pad |= festival.PAD_DOWN
        elif dy < -2:
            pad |= festival.PAD_UP
        d = self.dist(target)
        if self.step == 0 and 256 <= d < 1600:
            pad |= festival.PAD_CIRCLE
        elif self.step == 1 and (d >= 144 or self.timer < 4):
            pad |= festival.PAD_CIRCLE
        if d > 2500 and self.step == 0:
            pad |= festival.PAD_CROSS
        return pad

    def status(self) -> str:
        text = f"Goldfish {self.caught}  rare {self.rare}  scoop wear {min(self.wear, TEAR)}/{TEAR}"
        return text + ("  torn" if self.step == 3 else "")

    def sprites(self) -> list[tuple]:
        out = [(self.sx + 160, self.sy + 120, 16, "#6090c0" if self.dipped else "#e0e0e0")]
        colours = ("", "#ff7030", "#ff9040", "#ffb060", "#f0f0f0")
        for fish in self.fish:
            kind = fish.kind & 0x7F
            if kind:
                out.append((fish.sx + 160, fish.sy + 120, 6 if kind == RARE else 5, colours[kind]))
        return out

    def result(self) -> dict:
        caught, rare = min(self.caught, 99), min(self.rare, 99)
        return self.ctx.result(goldfish=caught, rare=rare, consolation=caught == 0 and rare == 0)


def play(ctx: festival.Context) -> dict:
    return festival.run(ctx, Goldfish(ctx))
