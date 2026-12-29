"""Rev 4 TwinBee time attack from TT.EXN.

Confirmed on the local Rev 4 dump: `BUNKASAI.EXN` `0x8015106C` shows the
`TWINBEE.BIN` instructions and hands over to `TT.EXN`. Scene `0x80136C64`
scrolls each stage until 1025, then runs one of four bosses chosen at
`0x801369F4`. Scroll speed `0x8013D160` follows the ship's height. The
ship has two spare lives and two shots in the air. A shot takes 2 from a
boss, or 4 with the twin shot. The number of bosses beaten is the result
at `0x800E7C1E`.
"""
from __future__ import annotations

import math

import festival
import tama

OVERLAY_PATH = "/CDROM/EXEDIR/TT.EXN"
BANK_PATH = "/CDROM/BUNKA/TWINBEE.BIN"
GROUPS = 0x801E81C0
KINDS = 0x801E81D0
SCENE_TABLE = 0x801564B0
PLAY_SCENE = 0x80136C64
STAGES = (
    (0x80151A80, 0x80151AC8),
    (0x80154520, 0x80154564),
    (0x80155D60, 0x80155D9C),
    (0x801564E0, 0x80156534),
)
HIT_BOXES = 0x80155B30
TARGET_BOXES = 0x80155C58
CELL_BOXES = 0x80155C78
BELL_KINDS = 0x80155B10
ATAN = 0x80159B10
ARM_TIMES = 0x801567B0
ANIMS = 0x80151A50
OBJ_ANIMS = 0x8014E34C
UNIT_Y = 0x80152C40
RALLY = ((0x80152D9C, 6, 5), (0x80152DC0, 6, 5), (0x80152DE4, 4, 4), (0x80152DFC, 6, 5))
CELL_PARTS = (
    (0x801559F0, 0x80155A08, 0x80155A20, 0x80155A28, 21, 14),
    (0x80155A34, 0x80155A4C, 0x80155A64, 0x80155A6C, -21, 11),
)
CELL_LOW = ((0x80155A78, 1, 20), (0x80155A84, -1, 17))
INTROS = (0x80152C54, 0x80150978, None, 0x80155E2C)
SPARKS = ((0x80155EC8, 0x80155EDC, 5), (0x80155EF0, 0x80155F04, 4))
DEFEAT = (253, 156, 156, 166 + 137)
PANEL = 0x80155E48

ONE = 0x10000
STAGE_END = 1025
TIME_MAX = 0x8CA0


def px(value: int) -> int:
    return value >> 16


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def cdiv(numer: int, denom: int) -> int:
    quotient = abs(numer) // denom
    return -quotient if numer < 0 else quotient


class Obj:
    __slots__ = ("x", "y", "vx", "vy", "kind", "state", "timer", "fired", "side", "index",
                 "angle", "seen", "base", "box", "alive", "hp", "extra", "target")

    def __init__(self, x=0, y=0, vx=0, vy=0, kind=0, box=None):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.kind = kind
        self.box = box
        self.state = self.timer = self.fired = self.side = self.index = self.angle = 0
        self.base = self.hp = self.extra = 0
        self.seen = False
        self.alive = True
        self.target = None

    @property
    def sx(self) -> int:
        return self.x >> 16

    @property
    def sy(self) -> int:
        return self.y >> 16


def overlap(ax: int, ay: int, a: tuple, bx: int, by: int, b: tuple) -> bool:
    return abs(ax + a[0] - bx - b[0]) < a[2] + b[2] and abs(ay + a[1] - by - b[1]) < a[3] + b[3]


class Whip:
    """One of the first boss's eight-joint arms (`0x801410A0`)."""

    def __init__(self, side: int):
        self.side = side
        self.angle = [3072] * 9
        self.length = [896] * 9
        self.history = [[(3072, 896)] * 4 for _ in range(9)]
        self.joints = [(0, 0)] * 8
        self.clock = 0
        self.sweep = 0

    def step(self, game: "TwinBee", x0: int, y0: int, x1: int, y1: int) -> None:
        dx, dy = x0 - x1, y0 - y1
        want = game.angle_of(dx, dy) & 0xFFF
        have = self.angle[8] & 0xFFF
        self.angle[8] = have
        if abs(have - want) <= 256:
            self.angle[8] = want
        else:
            turn = -256 if want < have else 256
            if (want > 3072 and have < 1024) or (want < 1024 and have > 3072):
                self.angle[8] = have - turn
                return
            self.angle[8] = have + turn
        self.angle[8] &= 0xFFF
        self.length[8] = clamp((math.isqrt(dx * dx + dy * dy) << 16) // 4096, 448, 896)
        for i in range(1, 9):
            row = self.history[i]
            row.append((self.angle[i], self.length[i]))
            row.pop(0)
            self.angle[i - 1], self.length[i - 1] = row[0]
        x, y = x0 * ONE, y0 * ONE
        joints = [(x0, y0)]
        for i in range(1, 8):
            x -= cdiv(self.length[i] * game.cos(self.angle[i]), 7)
            y -= cdiv(self.length[i] * game.sin(self.angle[i]), 7)
            joints.append((x >> 16, y >> 16))
        self.joints = joints


class TwinBee:
    title = "TwinBee time attack"
    controls = "Arrows move. Z shoots. X drops a missile on ground targets. Fly higher to scroll faster."
    width, height = 256, 240

    def __init__(self, ctx: festival.Context):
        self.ctx = ctx
        ov = self.ov = festival.load_overlay(ctx.image, "TT")
        if ov.u32(SCENE_TABLE + 8) != PLAY_SCENE:
            raise festival.FestivalError("TwinBee scene table is missing from TT.EXN")
        self.sine = tama.load_rsin_table(ctx.image)
        self.atan = ov.table("h", ATAN, 1025)
        self.hit = self.boxes(HIT_BOXES, 49)
        self.targets = self.boxes(TARGET_BOXES, 5)
        self.cells = self.boxes(CELL_BOXES, 35)
        self.bell_kinds = ov.table("B", BELL_KINDS, 21)
        arm = [value + 1 for value in ov.table("B", ARM_TIMES, 5)]
        self.arm_release = sum(arm[:4]) + 1
        self.arm_busy = sum(arm)
        self.death_time = self.cel_time(1, 0)
        self.drop_time = self.cel_time(2, 14)
        self.ground_time = {kind: self.anim_time(ov.u32(OBJ_ANIMS + (kind - 82) * 4)) for kind in range(96, 100)}
        self.intro = [self.seq_time(address, stage != 1) if address else 0 for stage, address in enumerate(INTROS)]
        self.defeat = list(DEFEAT)
        self.defeat[3] += self.seq_time(PANEL, True)
        self.unit_y = ov.table("h", UNIT_Y, 5)
        self.rally = [
            list(zip(*(ov.table("h", start + row * stride * 2, count) for row in range(3))))
            for start, stride, count in RALLY
        ]
        self.sparks = [
            list(zip(ov.table("i", xs, count), ov.table("i", ys, count))) for xs, ys, count in SPARKS
        ]
        self.waves = []
        for wave, ground in STAGES:
            air, low = [], []
            while ov.s16(wave) != -1:
                air.append((ov.s16(wave), ov.u16(wave + 2), ov.u8(wave + 4), ov.u8(wave + 5)))
                wave += 6
            while ov.s16(ground + 2) != -1:
                low.append((ov.s16(ground), ov.s16(ground + 2), ov.u16(ground + 4)))
                ground += 6
            self.waves.append((air, low))
        self.time = 0
        self.stage = 0
        self.lives = 2
        self.bell_count = 0
        self.frame = 0
        self.finished = False
        self.cleared = False
        self.prev = 0
        self.start_stage()

    def boxes(self, address: int, count: int) -> list[tuple]:
        ov = self.ov
        return [
            (ov.s16(a), ov.s16(a + 2), ov.u8(a + 4), ov.u8(a + 5))
            for a in range(address, address + count * 6, 6)
        ]

    def cel_time(self, anim: int, frame: int) -> int:
        cels = self.ov.u32(self.ov.u32(ANIMS + anim * 4))
        total = 0
        while True:
            total += self.ov.u8(cels + frame * 4 + 2)
            if self.ov.u8(cels + frame * 4 + 3):
                return total + 1
            frame += 1

    def anim_time(self, address: int) -> int:
        total = 0
        while (duration := self.ov.u8(address)) != 254:
            total += duration
            address += 3
        return total

    def seq_time(self, address: int, resumed: bool) -> int:
        total = 0
        if resumed:
            address += 4
        while self.ov.s16(address) >= 0:
            total += self.ov.s16(address + 2) + 1
            address += 4
        return total + 1

    def sin(self, angle: int) -> int:
        return tama.rsin(self.sine, angle)

    def cos(self, angle: int) -> int:
        return tama.rsin(self.sine, angle + 1024)

    def angle_of(self, dx: int, dy: int) -> int:
        ax, ay = abs(dx), abs(dy)
        if not ax and not ay:
            return 0
        if ay < ax:
            angle = self.atan[(ay << 10) // ax]
        else:
            angle = 1024 - self.atan[(ax << 10) // ay]
        if dx < 0:
            angle = 2048 - angle
        return -angle if dy < 0 else angle

    def aim(self, x: int, y: int) -> int:
        return self.angle_of((self.x - x) >> 16, (self.y - y) >> 16)

    # Stage flow -------------------------------------------------------

    def start_stage(self) -> None:
        self.scroll = 0
        self.speed = self.goal = 0x8000
        self.wave_at = self.ground_at = 0
        self.shots: list[Obj] = []
        self.missiles: list[Obj] = []
        self.enemies: list[Obj] = []
        self.ground: list[Obj] = []
        self.bullets: list[Obj] = []
        self.bells: list[Obj] = []
        self.boss: Obj | None = None
        self.parts: list[Obj] = []
        self.whips: list[Whip] = []
        self.phase = "scroll"
        self.wait = 0
        self.ticking = True
        self.respawn()

    def respawn(self) -> None:
        self.x, self.y = 0, 248 * ONE
        self.vx, self.vy = 0, -2 * ONE
        self.ship = "enter"
        self.ship_timer = 0
        self.safe = True
        self.level = 4
        self.weapon = 8
        self.option_weapon = 8
        self.options = False
        self.trail = [(0, 248)] * 27
        self.arm = 0
        self.arms = [0, 0]

    @property
    def sx(self) -> int:
        return self.x >> 16

    @property
    def sy(self) -> int:
        return self.y >> 16

    def option(self, slot: int) -> tuple[int, int]:
        return self.trail[slot * 9 + 8]

    def tick(self, pad: int) -> None:
        if self.finished:
            return
        pressed = pad & ~self.prev
        self.prev = pad
        self.frame += 1
        if self.ticking and self.time < TIME_MAX:
            self.time += 1
        self.scroll += self.speed
        if self.phase == "scroll" and px(self.scroll) >= STAGE_END:
            self.phase = "boss"
            self.make_boss()
        elif self.phase == "boss":
            self.step_boss()
        elif self.phase == "won":
            self.wait -= 1
            if self.wait <= 0:
                self.phase = "leave"
                self.ticking = False
                self.ship = "leave"
                self.ship_timer = 0
        if self.options:
            self.trail = [(self.sx, self.sy)] + self.trail[:-1]
        self.step_ship(pad, pressed)
        if self.finished:
            return
        self.step_shots()
        self.step_missiles()
        self.step_bells()
        self.step_enemies()
        self.step_ground()
        self.step_bullets()
        self.step_speed()
        self.collide()

    def step_speed(self) -> None:
        if px(self.scroll) >= STAGE_END:
            self.goal = 0
        else:
            y = self.sy
            goal = 0x30000 if y < 80 else 0x28000 - (((y - 80) // 32) << 15)
            self.goal = clamp(goal, 0x8000, 0x30000)
        self.speed += -1024 if self.goal < self.speed else 512
        if abs(self.speed - self.goal) < 4096:
            self.speed = self.goal

    # Ship -------------------------------------------------------------

    def step_ship(self, pad: int, pressed: int) -> None:
        free = False
        if self.ship == "enter":
            free = True
            if self.y < 192 * ONE:
                self.y = 192 * ONE
                self.ship = "safe"
                self.ship_timer = 0
                self.missiles.clear()
                free = False
        elif self.ship in ("safe", "play"):
            self.steer(pad, pressed)
            if self.ship == "safe":
                if self.ship_timer >= 90:
                    self.ship = "play"
                    self.safe = False
                else:
                    self.ship_timer += 1
        elif self.ship == "dead":
            free = True
            self.ship_timer += 1
            if self.ship_timer >= self.death_time:
                if self.lives == 0:
                    self.ticking = False
                    self.finished = True
                    return
                self.lives -= 1
                self.respawn()
                return
        elif self.ship == "leave":
            free = True
            self.vx = 0
            if self.y >= -16 * ONE:
                self.vy = -4 * ONE
            else:
                self.vy = 0
                self.ship_timer += 1
                if self.ship_timer > 91:
                    self.next_stage()
                    return
        self.x += self.vx
        self.y += self.vy
        if not free:
            self.x = clamp(self.x, -120 * ONE, 120 * ONE)
            self.y = clamp(self.y, 56 * ONE, 224 * ONE)
        for arm in range(2):
            if self.arms[arm]:
                self.arms[arm] += 1
                if self.arms[arm] > self.arm_busy:
                    self.arms[arm] = 0

    def next_stage(self) -> None:
        keep = self.level, self.weapon, self.option_weapon, self.options
        self.stage += 1
        if self.stage >= 4:
            self.cleared = True
            self.finished = True
            return
        self.start_stage()
        self.level, self.weapon, self.option_weapon, self.options = keep

    def steer(self, pad: int, pressed: int) -> None:
        dx = -1 if pad & festival.PAD_LEFT else 1 if pad & festival.PAD_RIGHT else 0
        dy = -1 if pad & festival.PAD_UP else 1 if pad & festival.PAD_DOWN else 0
        k = (self.level * 3) << 13 if dx and dy else self.level << 15
        self.vx, self.vy = dx * k, dy * k
        if pressed & festival.PAD_SQUARE:
            self.fire()
        if pressed & festival.PAD_CROSS:
            self.drop()

    def free_slot(self, first: int, count: int = 2) -> int | None:
        used = {shot.index for shot in self.shots}
        for slot in range(first, first + count):
            if slot not in used:
                return slot
        return None

    def fire(self) -> None:
        used = {shot.index for shot in self.shots}
        for slot in range(2):
            if self.weapon == 10:
                if not used & {slot, slot + 2, slot + 4}:
                    for offset, vx in ((0, 0), (2, -3), (4, 3)):
                        self.add_shot(self.sx, self.sy, vx, slot + offset, 10)
                    break
            elif slot not in used:
                self.add_shot(self.sx, self.sy, 0, slot, self.weapon)
                break
        if self.options:
            for option in range(3):
                slot = self.free_slot(6 + option * 2)
                if slot is not None:
                    x, y = self.option(option)
                    self.add_shot(x, y, 0, slot, self.option_weapon)

    def add_shot(self, x: int, y: int, vx: int, index: int, kind: int) -> None:
        shot = Obj(x * ONE, y * ONE, vx * ONE, -6 * ONE, kind)
        shot.index = index
        self.shots.append(shot)

    def spend(self, shot: Obj) -> None:
        shot.alive = False
        shot.vx = shot.vy = 0
        shot.timer = 5

    def drop(self) -> None:
        if all(self.arms):
            return
        used = {missile.index for missile in self.missiles}
        arm = self.arm
        sources = [(0, self.sx, self.sy)]
        if self.options:
            sources += [(2 + i * 2, *self.option(i)) for i in range(3)]
        fired = False
        for first, x, y in sources:
            slot = next((s for s in (first, first + 1) if s not in used), None)
            if slot is None:
                continue
            fired = True
            missile = Obj(x * ONE, y * ONE, 0, -4 * ONE)
            missile.index = slot
            missile.side = arm
            missile.timer = self.arm_release
            missile.base = self.scroll - (y - 96) * ONE
            missile.angle = x
            for target in self.ground:
                gap = y - target.sy
                if not target.state and not target.extra and 17 <= gap < 96 and abs(target.sx - x) < 32:
                    missile.target = target
                    missile.base = target.base
                    missile.angle = target.sx
                    target.extra = 1
                    break
            self.missiles.append(missile)
        if fired:
            self.arms[arm] = 1
            self.arm ^= 1

    def step_shots(self) -> None:
        for shot in self.shots:
            if shot.alive:
                shot.x += shot.vx
                shot.y += shot.vy
                if shot.sy < 0:
                    shot.alive = False
                    shot.timer = 1
            else:
                shot.timer -= 1
        self.shots = [shot for shot in self.shots if shot.alive or shot.timer > 0]

    def live_shots(self) -> list[Obj]:
        return [shot for shot in self.shots if shot.alive]

    def step_missiles(self) -> None:
        for missile in self.missiles:
            if missile.timer:
                missile.timer -= 1
                if missile.timer:
                    continue
                x, y = (self.sx, self.sy) if missile.index < 2 else self.option(missile.index // 2 - 1)
                missile.x = (x + (6 if missile.side else -6)) * ONE
                missile.y = (y - 16) * ONE
            missile.x += missile.vx
            missile.y += missile.vy
            gap = missile.angle - missile.sx
            missile.vx = 0 if abs(gap) < 2 else (gap << 12) + (2 * ONE if gap > 0 else -2 * ONE)
            ty = px(self.scroll - missile.base)
            if missile.sy < ty or missile.sy < 0:
                missile.alive = False
                if missile.target is not None:
                    self.destroy(missile.target)
                else:
                    for target in self.ground:
                        if abs(target.sx - missile.angle) < 8 and abs(target.sy - ty) < 8:
                            self.destroy(target)
        self.missiles = [missile for missile in self.missiles if missile.alive]

    def destroy(self, target: Obj) -> None:
        if not target.state:
            target.state = 1
            target.timer = self.drop_time

    def kill_ship(self) -> None:
        if self.safe or self.ship not in ("play", "safe"):
            return
        if px(self.scroll) < STAGE_END:
            self.speed = self.goal = 0x8000
        self.safe = True
        self.options = False
        self.ship = "dead"
        self.ship_timer = 0
        self.vx, self.vy = 0, ONE

    # Enemies ----------------------------------------------------------

    def spawn(self, kind: int, x: int, y: int, vx: int, vy: int, side: int, index: int) -> None:
        if len(self.enemies) >= 64:
            return
        enemy = Obj(x, y, vx, vy, kind)
        enemy.side, enemy.index = side, index
        self.enemies.append(enemy)

    def run_waves(self) -> None:
        air = self.waves[self.stage][0]
        while self.wave_at < len(air) and px(self.scroll) >= air[self.wave_at][0]:
            _, op, arg, extra = air[self.wave_at]
            self.wave_at += 1
            side = 80 if arg else -80
            if op == 48:
                x = arg - 256 if arg > 127 else arg
                self.bells.append(Obj(x * ONE, -16 * ONE, 0, (extra << 14) + ONE))
            elif op in (192, 194, 199):
                kind, count, vy = {192: (64, 6, 2), 194: (67, 4, 1), 199: (72, 6, 2)}[op]
                for i in range(count):
                    self.spawn(kind, side * ONE, (-16 - i * 16) * ONE, 0, vy * ONE, arg, i)
            elif op == 193:
                for i in range(3):
                    x = (48 + i * 16 if arg else -48 - i * 16) * ONE
                    angle = self.aim(x, -16)
                    if i != 1:
                        spread = 96 if i == 0 else -96
                        angle += spread if arg else -spread
                    self.spawn(65, x, -16, self.cos(angle) << 5, self.sin(angle) << 5, arg, i)
            elif op == 195:
                for i in range(6):
                    x = 144 + i * 16 if arg else -144 - i * 16
                    self.spawn(68, x * ONE, 56 * ONE, (-4 if arg else 4) * ONE, 0, arg, i)
            elif op == 196:
                for i in range(5):
                    self.spawn(69, 0, -16 * ONE, 0, 2 * ONE, arg, i)
            elif op == 197:
                for i in range(5):
                    self.spawn(70, (i * 32 - 64) * ONE, -16 * ONE, 0, 2 * ONE, arg, i)
            elif op == 198:
                for i in range(5):
                    self.spawn(71, (i * 32 - 64) * ONE, 256 * ONE, 0, -2 * ONE, arg, i)

    def enemy_fire(self, enemy: Obj, after: int, allowed: bool = True) -> None:
        if allowed and enemy.timer >= after and not enemy.fired:
            enemy.fired = 1
            self.aimed(enemy.sx, enemy.sy, 32)
        if enemy.seen:
            enemy.timer += 1

    def move_enemy(self, e: Obj) -> None:
        kind = e.kind
        if kind == 64:
            e.vx = -cdiv(e.y, 64) if e.side else cdiv(e.y, 64)
            self.enemy_fire(e, 25, self.stage != 0)
        elif kind == 65:
            self.enemy_fire(e, 25, self.stage != 0)
        elif kind == 67:
            v = self.sin(e.sy << 5) * 1536
            e.x = -v if e.side else v
            self.enemy_fire(e, 17)
        elif kind == 68:
            if e.state == 0:
                if (e.side and e.x <= 8 * ONE) or (not e.side and e.x >= -8 * ONE):
                    e.state = 1
                    e.angle = 7168 if e.side else 3072
            elif e.state == 1:
                e.x = self.cos(e.angle) * 768
                e.y = self.sin(e.angle) * 768 + 104 * ONE
                e.vx = 0
                if (e.side and e.angle < 3072) or (not e.side and e.angle > 7168):
                    e.state = 2
                e.angle += -64 if e.side else 64
            else:
                e.vx = (-4 if e.side else 4) * ONE
            self.enemy_fire(e, 61)
        elif kind == 69:
            c = abs(self.sin(cdiv(e.y, 3072)) << 9)
            e.x = (c + 16 * ONE) * (e.index - 2)
            self.enemy_fire(e, 25)
        elif kind == 70:
            e.x = (self.cos(e.angle * 30) << 9) * (e.index - 2)
            e.y = (e.angle - 16) * ONE + (self.sin(e.angle * 30) << 9) * (e.index - 2)
            e.angle += 1
            self.enemy_fire(e, 25)
        elif kind == 71:
            if e.state == 0:
                v, a = e.index - 2, e.y >> 16
                e.x = (v << 21) + v * a * a * 48
                if e.y < 84 * ONE:
                    e.vy = 0
                    e.state, e.angle = 1, 1024
            elif e.state == 1:
                e.y = (self.cos(e.angle) << 9) + 80 * ONE
                if e.angle > 3200:
                    e.vy = 2 * ONE
                    e.state = 2
                e.angle += 48
            else:
                self.enemy_fire(e, 5)
        elif kind == 72:
            if e.state == 0:
                if e.y >= self.y:
                    e.vy = 0
                    e.vx = (-2 if e.side else 2) * ONE
                    e.state = 1
            elif (e.side and self.x >= e.x) or (not e.side and e.x >= self.x):
                e.vx, e.vy = 0, -2 * ONE
            self.enemy_fire(e, 25)

    def step_enemies(self) -> None:
        self.run_waves()
        for e in self.enemies:
            self.move_enemy(e)
            e.x += e.vx
            e.y += e.vy
            x, y = e.sx, e.sy
            if e.seen:
                if x < -144 or x > 144 or y < -16 or y > 256:
                    e.alive = False
            elif -127 <= x < 128 and 0 < y < 240:
                e.seen = True
        self.enemies = [e for e in self.enemies if e.alive]

    def step_ground(self) -> None:
        low = self.waves[self.stage][1]
        while self.ground_at < len(low) and px(self.scroll) >= low[self.ground_at][1]:
            x, at, kind = low[self.ground_at]
            self.ground_at += 1
            target = Obj(x * ONE, 0, kind=kind)
            target.base = at * ONE
            self.ground.append(target)
        for target in self.ground:
            target.y = self.scroll - target.base
            if target.state == 0:
                if target.timer == 41 + self.ground_time.get(target.kind, 32):
                    target.timer = 0
                    if target.sy < 192 and (abs(self.sx - target.sx) >= 32 or abs(self.sy - target.sy) >= 32):
                        target.fired = 1
                        self.aimed(target.sx, target.sy, 32)
                target.timer += 1
            elif target.state == 1:
                target.timer -= 1
                if target.timer <= 0:
                    hundredths = (self.time % 60) * 100 // 60
                    if hundredths in (0, 33):
                        target.state = 2
                        target.kind = 110 if hundredths == 0 else 111
                    else:
                        target.alive = False
            if target.sy >= 249:
                target.alive = False
        self.ground = [t for t in self.ground if t.alive]

    def bullet(self, x: int, y: int, speed: int, angle: int, kind: int = 160) -> None:
        if len(self.bullets) >= 128:
            return
        box = self.hit[2] if kind in (169, 170, 172) else self.hit[5] if kind == 171 else self.hit[3]
        shot = Obj(x * ONE, y * ONE, self.cos(angle) * speed, self.sin(angle) * speed, kind, box)
        shot.angle = (angle + 2048) & 0xFFFF
        self.bullets.append(shot)

    def aimed(self, x: int, y: int, speed: int, kind: int = 160) -> None:
        self.bullet(x, y, speed, self.aim(x * ONE, y * ONE), kind)

    def spread(self, x: int, y: int, gap: int, speed: int, kind: int = 160) -> None:
        base = self.aim(x * ONE, y * ONE)
        for angle in (base, base - gap, base + gap):
            self.bullet(x, y, speed, angle, kind)

    def fan(self, x: int, y: int, step: int, speed: int, kind: int = 160) -> None:
        base = self.aim(x * ONE, y * ONE)
        for i in range(9):
            offset = 0 if i == 0 else -(i // 2 + 1) * step if i & 1 else (i // 2) * step
            self.bullet(x, y, speed, base + offset, kind)

    def spark(self, x: int, y: int) -> None:
        if len(self.bullets) >= 128:
            return
        shot = Obj(x * ONE, y * ONE, kind=173, box=(0, 0, 2, 0))
        shot.base = self.boss.sx
        self.bullets.append(shot)

    def step_bullets(self) -> None:
        for b in self.bullets:
            if b.kind == 172 and b.timer < 256:
                b.timer += 1
                want = (self.aim(b.x, b.y) + 2048) & 0xFFF
                v = b.angle
                if v < 2048:
                    v += 24 if v < want < v + 2048 else -24
                if v >= 2048:
                    v += -24 if v - 2048 < want < v else 24
                v &= 0xFFF
                b.angle = v
                b.vx, b.vy = self.cos(v - 2048) * 24, self.sin(v - 2048) * 24
            elif b.kind == 173:
                if b.timer == 15:
                    b.state = 1
                if b.state == 0 and self.boss is not None:
                    b.x += (self.boss.sx - b.base) * ONE
                    b.base = self.boss.sx
                elif b.state == 1:
                    b.extra += 4
                    if b.extra >= 32:
                        b.extra, b.vy, b.state = 32, 4 * ONE, 2
                    b.box = (0, b.extra >> 1, 2, b.extra >> 1)
                b.timer += 1
            b.x += b.vx
            b.y += b.vy
            if not (-16 <= b.sy <= 256 and -136 <= b.sx <= 136):
                b.alive = False
        self.bullets = [b for b in self.bullets if b.alive]

    def step_bells(self) -> None:
        for bell in self.bells:
            bell.vy += bell.extra
            bell.x += bell.vx
            bell.y += bell.vy
        self.bells = [b for b in self.bells if b.alive and b.sy < 257]

    def hit_bell(self, bell: Obj, gap: int) -> None:
        self.bell_count += 1
        if bell.state == 0:
            bell.state = 1
        if bell.state == 1:
            if self.bell_count >= 21:
                self.bell_count = 1
                bell.fired += 1
                if bell.fired >= 2:
                    self.bell_count = 0
                    bell.state = 2
            kind = self.bell_kinds[self.bell_count]
            if (kind == 1 and self.weapon == 9) or (kind == 2 and self.level >= 10) or (kind == 3 and self.options):
                kind = 0
            bell.kind = kind
        elif bell.state == 2:
            if self.bell_count >= 4:
                bell.state, bell.extra, bell.vy, bell.vx = 3, 0, 2 * ONE, 0
                return
        else:
            bell.alive = False
        bell.extra, bell.vy = 4096, -98304
        bell.vx = 4096 if gap < -1 else -4096 if gap >= 2 else 0

    def take_bell(self, bell: Obj) -> None:
        if bell.state in (1, 2):
            bell.alive = False
            if bell.kind == 1:
                self.weapon = self.option_weapon = 9
            elif bell.kind == 2:
                self.level += 1
            elif bell.kind == 3 and not self.options:
                self.options = True
                self.trail = [(self.sx, self.sy)] * 27
            elif bell.kind == 6:
                self.level = max(1, self.level - 1)
        elif bell.state == 3 and not self.safe:
            bell.alive = False
            self.kill_ship()

    # Bosses -----------------------------------------------------------

    def make_boss(self) -> None:
        self.bells.clear()
        start, hp, stop = ((-64, 96, 80), (-48, 96, 80), (-80, 128, 64), (-64, 224, 64))[self.stage]
        boss = self.boss = Obj(0, start * ONE)
        boss.hp = hp
        boss.base = stop
        boss.angle = 1024 if self.stage == 1 else 0
        self.parts = []
        self.whips = []
        self.weak: tuple | None = None
        self.weak_at = (0, 0)
        self.shield: list[tuple[int, int, tuple]] = []
        self.orb: Obj | None = None
        self.swing = [0, 1]
        self.spin = [0, 0]
        self.ring = [0, -2048, 0, 0, 0, 0, 0, 0]
        self.turn = 0
        self.sub = 0
        self.pods: list[list[int]] = []
        self.pod = [0, 0, 0, 0, 0, 0]
        if self.stage == 0:
            self.armor, self.body = [], [self.targets[1]]
            self.whips = [Whip(28), Whip(-28)]
            for whip in self.whips:
                whip.step(self, whip.side, start - 34, 0, 0)
        elif self.stage == 1:
            self.armor, self.body = [self.hit[7], self.hit[8]], [self.hit[9]]
            self.step_ring()
        elif self.stage == 2:
            self.armor, self.body = [self.cells[1], self.cells[2]], []
            for _ in range(4):
                part = Obj()
                part.hp = 96
                self.parts.append(part)
            self.pose = 11
            self.low = 2
            self.place_cells()
        else:
            self.armor, self.body = [self.cells[31], self.cells[32], self.cells[33]], []

    def place_cells(self) -> None:
        ov = self.ov
        m = self.pose % 3
        for part, (kind, frame, xs, ys, guard, base) in zip(self.parts, CELL_PARTS):
            index = ov.u8(frame + self.pose)
            if ov.u8(kind + self.pose) == 2 and index != 3:
                index += 3
            part.x, part.y, part.box = ov.s16(xs + m * 2), ov.s16(ys + m * 2), self.cells[index]
            part.target = (guard, 9, self.cells[base + m])
        for part, (ys, side, base) in zip(self.parts[2:], CELL_LOW):
            part.x, part.y, part.box = 38 * side, ov.s16(ys + self.low * 2), self.cells[23]
            part.target = (26 * side, 36, self.cells[base + self.low])

    def step_boss(self) -> None:
        b = self.boss
        if b.state == 0:
            b.y += ONE
            if b.sy >= b.base:
                b.y = b.base * ONE
                b.state = 2
                b.timer = self.intro[self.stage]
        elif b.state == 2:
            b.timer -= 1
            if b.timer <= 0:
                b.state, b.timer = 1, 0
                self.weak = (self.targets[0], self.hit[6], self.cells[0], self.cells[30])[self.stage]
        else:
            (self.boss_one, self.boss_two, self.boss_three, self.boss_four)[self.stage](b)
        if self.phase != "boss":
            return
        if self.stage == 0 and b.index == 0:
            self.step_whips(b)
            if b.state == 1:
                if b.timer >= 24:
                    for whip in self.whips:
                        self.aimed(*whip.joints[7], 24, 168)
                    b.timer = 0
                else:
                    b.timer += 1
                if b.hp < 0:
                    b.index, b.timer = 3, 0
                    self.weak = None
                    self.whips = []
        elif self.stage == 1 and b.state != 1:
            self.step_ring()
        self.hit_boss(b)

    def step_whips(self, b: Obj) -> None:
        for i, whip in enumerate(self.whips):
            x0, y0 = b.sx + whip.side, b.sy - 34
            up = bool(self.turn) != bool(i)
            if whip.clock < 256:
                x1, y1 = self.sx, self.sy
                whip.sweep = 1024 if up else 9216
            else:
                x1 = x0 + cdiv(self.cos(whip.sweep), 64)
                y1 = y0 + cdiv(self.sin(whip.sweep), 64)
                whip.sweep += 48 if up else -48
                if (up and whip.sweep >= 9216) or (not up and whip.sweep <= 1024):
                    whip.clock = 0
                    if i:
                        self.turn ^= 1
            whip.clock += 1
            whip.step(self, x0, y0, x1, y1)

    def follow(self, b: Obj) -> None:
        d = self.sx - b.sx
        if abs(d) < 2:
            b.x = self.sx * ONE
        else:
            b.x += 16384 if d > 0 else -16384
        b.x = clamp(b.x, -80 * ONE, 80 * ONE)

    def boss_one(self, b: Obj) -> None:
        if b.index == 0:
            self.follow(b)
            return
        if b.index == 3:
            b.timer += 1
            if b.timer >= 96 + 136:
                b.index, b.timer = 1, 0
                for k in range(4):
                    part = Obj((k + 2) * 16 - 56, self.unit_y[k], box=self.targets[3])
                    part.hp = 24
                    self.parts.append(part)
                self.weak_at = (0, self.unit_y[4])
                self.weak = self.targets[4]
            return
        self.follow(b)
        self.swing[0] += self.swing[1]
        if self.swing[0] >= 2048:
            self.swing[0] = 0
        pose = (self.swing[0] >> 8) + 1
        self.swing[1] = min(256, self.swing[1] + 1)
        if b.timer >= 48:
            if pose == b.extra * 2 + 1:
                (self.spread if b.index == 1 else self.fan)(b.sx, b.sy, 256, 32, 170)
                for x, y, angle in self.rally[b.extra]:
                    self.bullet(b.sx + x, b.sy + y, 32, angle, 169)
                b.extra = (b.extra + 1) % 4
                b.timer = 0
        else:
            b.timer += 1
        if b.index == 1 and not any(part.alive for part in self.parts):
            b.index, b.hp = 2, 72
        elif b.index == 2 and b.hp < 0:
            self.win_stage()

    def step_ring(self) -> None:
        ring = self.ring
        self.shield = []
        angle = ring[0] & 0xFFF
        for _ in range(8):
            index = ((angle + 64) & 0xFFF) // 128
            a = -1024 - angle
            x = cdiv(self.cos(a), 85) + ring[3]
            y = ring[4] - 24 + cdiv(self.sin(a), 128 if 8 <= index < 25 else 171)
            self.shield.append((x, y, self.hit[17 + index], index))
            angle += 512
        spin = ring[1]
        ring[0] = (ring[0] + cdiv(spin, 256)) & 0xFFFF
        if spin < 0:
            ring[1] = spin + 128 if spin < -2048 else -2048
        else:
            ring[1] = spin - 128 if spin > 2048 else 2048
        if abs(ring[1]) > 2048:
            d = ring[2] - cdiv(cdiv(ring[1], 256), 4)
            if abs(d) < 2:
                d = 0
            else:
                d += -2 if d < 2048 else 2
            ring[2] = d & 0xFFF

    def boss_two(self, b: Obj) -> None:
        ring = self.ring
        b.x = (self.cos(b.angle) * 3) << 9
        b.y = (self.sin(b.angle * 2) << 9) + 80 * ONE
        if b.hp < 32 and b.angle in (1024, 3072, 5120, 7168):
            back = b.angle in (1024, 5120)
            if self.turn == 0:
                self.turn, ring[5] = 1, 0
            elif self.turn == 1:
                ring[5] += 16
                if ring[5] >= 1024:
                    ring[6] = 7168 if back else 3072
                    self.turn = 2
            elif self.turn == 2:
                ring[3] = cdiv(self.cos(ring[6]), 40)
                ring[4] = cdiv(self.sin(ring[6]), 51) + 80
                ring[6] += -32 if back else 32
                if (back and ring[6] <= 3072) or (not back and ring[6] >= 7168):
                    ring[3] = ring[4] = 0
                    self.turn = 3
            elif self.turn == 3:
                ring[5] += 32
                if ring[5] >= 2048:
                    self.turn = 4
            else:
                b.angle += 8
                b.timer = 0
                self.turn = 0
        else:
            b.angle += 8
            if b.angle > 8192:
                b.angle -= 8192
        self.step_ring()
        if self.turn == 0:
            if b.timer >= 96:
                if b.hp < 32:
                    self.spread(b.sx, b.sy, 256, 24)
                else:
                    self.aimed(b.sx, b.sy, 24)
                b.timer = 0
            else:
                b.timer += 1
        if b.hp < 0:
            self.win_stage()

    def boss_three(self, b: Obj) -> None:
        if b.index == 0:
            s = b.extra
            if s in (0, 2):
                b.x = self.sin(b.angle) * 1280
                b.y = (64 if s == 0 else 48) * ONE
                b.angle += 8 if s == 0 else 16
                if b.angle >= 8192:
                    b.angle, b.extra = 0, s + 1
            elif s == 1:
                b.y -= 0x8000
                if b.y <= 48 * ONE:
                    b.y, b.extra = 48 * ONE, 2
            elif s == 3:
                b.y += 0x8000
                if b.y >= 64 * ONE:
                    b.y, b.extra = 64 * ONE, 0
            elif s == 4:
                if b.y < 64 * ONE:
                    b.y += 0x8000
                else:
                    b.y, b.extra = 64 * ONE, 5
            elif s == 5:
                if abs(b.x) < ONE:
                    b.x, b.extra = 0, 6
                else:
                    b.x += ONE if b.x < 0 else -ONE
            else:
                b.index, b.extra, b.angle, b.timer = 1, 0, 0, 128
                self.weak = self.cells[0]
                for part in self.parts:
                    part.alive = False
            if b.hp < 0:
                b.hp, b.extra = 160, 4
                self.weak = None
        else:
            b.x = self.sin(b.angle) * 1280
            b.y = (self.cos(b.angle << 2) << 7) + 56 * ONE
            b.angle += 16
        if b.index == 0:
            for limit, pose in ((63, 11), (59, 10), (55, 9), (51, 8)):
                if b.sy >= limit:
                    self.pose = pose
                    break
            if b.extra == 0:
                self.low = {0: 2, 62: 1, 64: 0, 72: 1, 78: 2}.get(b.timer, self.low)
                if b.timer == 64:
                    self.aimed(b.sx, b.sy + 56, 24, 168)
                    for part, side in ((self.parts[2], 38), (self.parts[3], -38)):
                        if part.alive:
                            for angle in (1024, 768, 1280):
                                self.bullet(b.sx + side, b.sy + 62, 24, angle, 168)
                if b.timer >= 128:
                    b.timer = 0
            elif b.extra == 2:
                if b.timer >= 64:
                    b.timer = 0
                    self.spread(b.sx, b.sy + 56, 256, 32, 168)
                if b.fired >= 8:
                    b.fired = 0
                    for part, side in ((self.parts[0], 56), (self.parts[1], -56)):
                        if part.alive:
                            self.bullet(b.sx + side, b.sy + 16, 32, 1024, 171)
            b.timer += 1
            b.fired += 1
            self.place_cells()
            return
        t = b.timer
        if t in (128, 256):
            angle = self.aim(b.x, b.y)
            for i in range(384, 1664, 256):
                self.bullet(b.sx - 18, b.sy + 10, 24, angle + i, 172)
            for i in range(384, 1664, 256):
                self.bullet(b.sx + 18, b.sy + 10, 24, angle - i, 172)
        if t in (376, 512):
            self.fan(b.sx - 18, b.sy + 10, 192, 40)
        if t in (384, 504):
            self.fan(b.sx + 18, b.sy + 10, 192, 40)
        b.timer = 0 if t >= 512 else t + 1
        if b.hp < 0:
            self.win_stage()

    def boss_four(self, b: Obj) -> None:
        if b.index < 2:
            if b.extra == 0:
                d = self.x - self.spin[0]
                self.spin[0] = self.x if abs(d) < 16384 else self.spin[0] + (16384 if d > 0 else -16384)
                self.spin[0] = clamp(self.spin[0], -64 * ONE, 64 * ONE)
                b.x = (self.sin(self.spin[1]) << 9) + self.spin[0]
                self.spin[1] += 8
                if self.spin[1] > 4096:
                    self.spin[1] = 0
                self.four_sweep(b)
            elif b.extra == 1:
                if b.x < -32 * ONE:
                    b.x += ONE
                elif b.x > 32 * ONE:
                    b.x -= ONE
                else:
                    b.extra, self.sub = 2, 0
            elif b.index == 0:
                self.four_pods(b)
            else:
                self.four_orb(b)
        if b.hp < 0:
            if b.index == 0:
                if b.extra == 2:
                    if self.sub < 128:
                        self.sub = 128
                else:
                    b.index, b.timer, self.sub = 16, 0, 0
            elif b.index == 1:
                self.win_stage()
            elif b.timer >= 60:
                b.index, b.hp = 1, 256
            else:
                b.timer += 1

    def four_sweep(self, b: Obj) -> None:
        if self.sub == 0:
            b.timer, self.sub = 0, 16 if b.index else 64
        elif self.sub == 16:
            if b.timer >= 60:
                self.sub = 64
        elif self.sub == 64:
            t = b.timer
            if b.index == 0:
                if t % 384 == 192:
                    self.fan(b.sx, b.sy + 8, 128, 48, 170)
                if t & 7 == 7:
                    base = self.aim(b.sx * ONE, (b.sy + 8) * ONE)
                    self.bullet(b.sx, b.sy + 8, 24, base + b.angle * b.side)
                    b.angle += 64
                    if b.angle > 768:
                        b.angle = 0
                    b.side = -1 if b.side == 1 else 1
            elif t < 128:
                if self.sy < 120:
                    b.timer = t = 128
                if t & 0x1F == 31:
                    for x, y in self.sparks[(self.frame >> 4) & 1]:
                        self.spark(b.sx - x, b.sy + y)
                        self.spark(b.sx + x, b.sy + y)
            elif t < 256:
                if t & 1:
                    self.bullet(b.sx, b.sy + 8, 48, ((t & 0x7F) << 6) - 1024, 161)
            elif t & 0x3F == 63:
                a = self.aim(b.sx * ONE, (b.sy + 8) * ONE) & 0x7F
                for i in range(-256, 2304, 128):
                    self.bullet(b.sx, b.sy + 8, 72, a + i)
            if b.timer >= 384:
                self.sub = 160
        else:
            b.extra, self.sub = 1, 0
        b.timer += 1

    def four_pods(self, b: Obj) -> None:
        pod = self.pod
        s = self.sub
        if s == 0:
            b.timer = 0
            self.pod = pod = [8 * ONE, -ONE, 1024, 0, 16, 0]
            self.pods = [[0, 8] for _ in range(3)]
            self.sub = 64
        elif s == 64:
            pod[2] = -1024 if pod[0] > 32 * ONE else 1024
            if pod[0] > 32 * ONE and pod[1] <= 0:
                pod[2] = 0
                self.sub = 80
            pod[3] += 16384
            pod[0] += pod[1]
            pod[1] += pod[2]
            self.pods[1][0] = cdiv(-pod[3], ONE)
            self.pods[2][0] = cdiv(pod[3], ONE)
            for item in self.pods:
                item[1] = cdiv(pod[0], ONE)
        elif s == 80:
            b.timer, self.sub = 0, 81
        elif s == 81:
            if b.timer >= 32:
                b.timer, self.sub = 0, 82
        elif s == 82:
            b.timer, self.sub, pod[5] = 0, 83, 0
        elif s == 83:
            if b.timer & 7 == 7:
                if pod[4] == 18:
                    spots = [(b.sx + x, b.sy + y) for x, y in self.pods]
                    first, second, third = (spots[(pod[5] + k) % 3] for k in range(3))
                    angle = self.aim(first[0] * ONE, first[1] * ONE)
                    for i in range(0, 4096, 1024):
                        self.bullet(*first, 24, angle + i)
                        self.bullet(*second, 24, i)
                        self.bullet(*third, 24, i + 512)
                pod[4] = 16 if pod[4] + 1 >= 22 else pod[4] + 1
            pod[5] = (pod[5] + 1) % 3
            if b.timer >= 384:
                self.sub = 128
        elif s == 128:
            self.pods = []
            b.timer, self.sub = 0, 129
        elif s == 129:
            if b.timer >= 64:
                self.sub = 160
        else:
            self.end_four(b)
        b.timer += 1

    def four_orb(self, b: Obj) -> None:
        orb = self.orb
        s = self.sub
        if s == 0:
            self.orb = Obj(0, 8 * ONE, box=(0, 0, 0, 0))
            self.sub = 64
        elif s == 64:
            orb.extra += 32
            orb.y += 0x8000
            size = orb.extra * 48 // 4096
            orb.box = (0, 0, size, size)
            if orb.extra >= 4096:
                self.sub = 80
        elif s == 80:
            if orb.timer >= 60:
                self.sub = 81
            else:
                orb.timer += 1
        elif s == 81:
            orb.angle = self.aim(b.sx * ONE, (b.sy + 72) * ONE)
            orb.x, orb.y = cdiv(orb.x, ONE) * ONE, cdiv(orb.y, ONE) * ONE
            self.sub = 82
        elif s == 82:
            orb.x += self.cos(orb.angle) * 28
            orb.y += self.sin(orb.angle) * 28
            x, y = b.sx + cdiv(orb.x, ONE), b.sy + cdiv(orb.y, ONE)
            if y > 312 or y < -72 or x < -200 or x > 200:
                self.sub = 160
        else:
            self.orb = None
            self.end_four(b)

    def end_four(self, b: Obj) -> None:
        b.extra, self.sub = 0, 0
        self.spin = [b.x, 0]

    def damage(self, shot: Obj) -> int:
        if shot.index >= 6:
            return 1
        return 4 if shot.kind == 9 else 2

    def block(self, x: int, y: int, box: tuple, part: Obj | None = None) -> None:
        if overlap(self.sx, self.sy, self.hit[0], x, y, box):
            self.kill_ship()
        for shot in self.shots:
            if shot.alive and overlap(shot.sx, shot.sy, self.hit[1], x, y, box):
                self.spend(shot)
                if part is not None:
                    part.hp -= self.damage(shot)
                    if part.hp < 0:
                        part.alive = False

    def hit_core(self, b: Obj) -> None:
        if self.stage == 1 and self.turn:
            return
        shot_box = self.hit[1]
        for shot in self.shots:
            if not shot.alive:
                continue
            if self.weak and overlap(shot.sx, shot.sy, shot_box, b.sx + self.weak_at[0], b.sy + self.weak_at[1], self.weak):
                self.spend(shot)
                if not (self.stage == 0 and b.index == 1):
                    b.hp -= self.damage(shot)
            elif any(overlap(shot.sx, shot.sy, shot_box, b.sx, b.sy, box) for box in self.armor):
                self.spend(shot)
        for box in self.armor + self.body:
            if overlap(self.sx, self.sy, self.hit[0], b.sx, b.sy, box):
                self.kill_ship()
                break

    def hit_boss(self, b: Obj) -> None:
        if self.stage == 0:
            if b.index == 1:
                for part in self.parts:
                    if part.alive:
                        x, y = b.sx + part.x, b.sy + part.y
                        for shot in self.shots:
                            if shot.alive and overlap(shot.sx, shot.sy, self.hit[1], x, y, part.box):
                                self.spend(shot)
                                part.hp -= self.damage(shot)
                                if part.hp < 0:
                                    part.alive = False
            self.hit_core(b)
            for whip in self.whips:
                for x, y in whip.joints:
                    self.block(x, y, self.targets[2])
        elif self.stage == 1:
            self.hit_core(b)
            ring = self.ring
            for dx, dy, box, index in self.shield:
                x, y = b.sx + dx, b.sy + dy
                if overlap(self.sx, self.sy, self.hit[0], x, y, box):
                    self.kill_ship()
                for shot in self.shots:
                    if shot.alive and overlap(shot.sx, shot.sy, self.hit[1], x, y, box):
                        self.spend(shot)
                        if b.state != 1 or self.turn:
                            continue
                        if 32 <= b.hp < 64:
                            ring[7] += 1
                            if ring[7] & 7 == 7:
                                self.bullet(x, y, 24, 3072 - (index << 7))
                        if 0 < index < 16:
                            ring[1] = -16384 + ((index * 1843 - 14744) if index >= 9 else 0)
                        elif index >= 17:
                            ring[1] = 16384 + ((index * 1843 - 44232) if index < 24 else 0)
        elif self.stage == 2:
            for part in self.parts:
                if part.alive:
                    gx, gy, guard = part.target
                    if part.x and abs(part.x) == 38:
                        self.block(b.sx + gx, b.sy + gy, guard)
                        self.block(b.sx + part.x, b.sy + part.y, part.box, part)
                    else:
                        self.block(b.sx + part.x, b.sy + part.y, part.box, part)
                        self.block(b.sx + gx, b.sy + gy, guard)
            self.hit_core(b)
        else:
            self.hit_core(b)
            for x, y in self.pods:
                self.block(b.sx + x, b.sy + y, self.cells[34])
            if self.orb is not None:
                x, y = b.sx + cdiv(self.orb.x, ONE), b.sy + cdiv(self.orb.y, ONE)
                if overlap(self.sx, self.sy, self.hit[0], x, y, self.orb.box):
                    self.kill_ship()

    def win_stage(self) -> None:
        self.phase = "won"
        self.wait = self.defeat[self.stage]
        self.safe = True
        self.boss = None
        self.parts = []
        self.whips = []
        self.pods = []
        self.orb = None

    # Collisions -------------------------------------------------------

    def collide(self) -> None:
        me, shot_box, foe = self.hit[0], self.hit[1], self.hit[2]
        if self.phase == "won":
            self.safe = True
        if self.ship in ("enter", "safe", "play"):
            for e in self.enemies:
                if e.kind == 71 and e.state < 2:
                    continue
                if overlap(self.sx, self.sy, me, e.sx, e.sy, foe):
                    e.alive = False
                    self.kill_ship()
            for b in self.bullets:
                if b.kind == 173 and not b.state:
                    continue
                if overlap(self.sx, self.sy, me, b.sx, b.sy, b.box):
                    b.alive = False
                    self.kill_ship()
            if self.ship in ("safe", "play"):
                for bell in self.bells:
                    if overlap(self.sx, self.sy, me, bell.sx, bell.sy, self.hit[4]):
                        self.take_bell(bell)
            for item in self.ground:
                if item.state == 2 and overlap(self.sx, self.sy, me, item.sx, item.sy, self.hit[4]):
                    item.alive = False
                    if item.kind == 110:
                        self.enemies.clear()
                        self.bullets.clear()
                    else:
                        self.weapon = 10
        if self.options:
            for slot in range(3):
                x, y = self.option(slot)
                for e in self.enemies:
                    if e.alive and not (e.kind == 71 and e.state < 2) and overlap(x, y, shot_box, e.sx, e.sy, foe):
                        e.alive = False
                for b in self.bullets:
                    if b.alive and b.kind not in (171, 173) and overlap(x, y, me, b.sx, b.sy, b.box):
                        b.alive = False
        for shot in self.shots:
            if not shot.alive:
                continue
            for e in self.enemies:
                if e.alive and not (e.kind == 71 and e.state < 2) and overlap(shot.sx, shot.sy, shot_box, e.sx, e.sy, foe):
                    e.alive = False
                    self.spend(shot)
            for b in self.bullets:
                if b.alive and b.kind in (162, 169, 170, 172) and overlap(shot.sx, shot.sy, shot_box, b.sx, b.sy, b.box):
                    b.alive = False
                    self.spend(shot)
                    if b.kind != 172:
                        break
            if self.ship in ("safe", "play"):
                for bell in self.bells:
                    if bell.alive and overlap(shot.sx, shot.sy, shot_box, bell.sx, bell.sy, self.hit[4]):
                        self.hit_bell(bell, shot.sx - bell.sx)
                        self.spend(shot)
        self.enemies = [e for e in self.enemies if e.alive]
        self.bullets = [b for b in self.bullets if b.alive]
        self.bells = [b for b in self.bells if b.alive]
        self.ground = [g for g in self.ground if g.alive]

    # Host -------------------------------------------------------------

    def autopilot(self) -> int:
        """Headless pilot: chase targets, sidestep bullets, and tap fire."""
        target = 0
        if self.boss is not None:
            parts = [p for p in self.parts if p.alive] if self.stage == 0 else []
            target = self.boss.sx + (parts[0].x if parts else 0)
        else:
            ahead = [e for e in self.enemies if e.seen and e.sy < self.sy - 20]
            if ahead:
                target = min(ahead, key=lambda e: abs(e.sx - self.sx)).sx
        target = clamp(target, -110, 110)
        pad = 0
        danger = [b for b in self.bullets + self.enemies
                  if abs(b.sx - self.sx) < 18 and -30 < self.sy - b.sy < 40]
        if danger:
            threat = min(danger, key=lambda b: abs(b.sy - self.sy))
            away = 1 if self.sx >= threat.sx else -1
            if abs(self.sx) > 100:
                away = -1 if self.sx > 0 else 1
            pad |= festival.PAD_RIGHT if away > 0 else festival.PAD_LEFT
        elif abs(target - self.sx) > 2:
            pad |= festival.PAD_RIGHT if target > self.sx else festival.PAD_LEFT
        want_y = 210 if self.boss is not None else 150
        if self.sy < want_y - 2:
            pad |= festival.PAD_DOWN
        elif self.sy > want_y + 2:
            pad |= festival.PAD_UP
        if self.frame % max(2, self.ctx.mash_every // 2) == 0:
            pad |= festival.PAD_SQUARE
        if self.frame % 16 == 0 and any(
            not g.state and 17 <= self.sy - g.sy < 96 and abs(g.sx - self.sx) < 32 for g in self.ground
        ):
            pad |= festival.PAD_CROSS
        return pad

    def status(self) -> str:
        text = f"Stage {min(self.stage + 1, 4)}  time {format_time(self.time)}  lives {self.lives}"
        if self.boss is not None:
            text += f"  boss {max(self.boss.hp, 0)}"
        return text

    def sprites(self) -> list[tuple]:
        out = []
        for g in self.ground:
            colour = ("#8a6a40", "#403020", "#40e080")[g.state]
            out.append((g.sx + 128, g.sy, 6, colour))
        for bell in self.bells:
            out.append((bell.sx + 128, bell.sy, 6, "#f0c040" if bell.state else "#e0e0e0"))
        if self.boss is not None:
            b = self.boss
            box = (self.body or self.armor)[0]
            out.append((b.sx + 128 + box[0], b.sy + box[1], max(box[2], 8), "#a04080"))
            if self.weak:
                out.append((b.sx + 128 + self.weak_at[0] + self.weak[0], b.sy + self.weak_at[1] + self.weak[1], 6, "#ff80c0"))
            for whip in self.whips:
                out += [(x + 128, y, 4, "#c08040") for x, y in whip.joints]
            if self.stage == 1:
                out += [(b.sx + 128 + x, b.sy + y, 5, "#c08040") for x, y, _, _ in self.shield]
            out += [(b.sx + 128 + x, b.sy + y, 10, "#c08040") for x, y in self.pods]
            if self.orb is not None:
                out.append((b.sx + 128 + cdiv(self.orb.x, ONE), b.sy + cdiv(self.orb.y, ONE), max(2, self.orb.box[2]), "#ff60ff"))
            for part in self.parts:
                if part.alive:
                    out.append((b.sx + 128 + part.x, b.sy + part.y, 5, "#e06060"))
        for e in self.enemies:
            out.append((e.sx + 128, e.sy, 6, "#e05050"))
        for s in self.shots:
            if s.alive:
                out.append((s.sx + 128, s.sy, 2, "#80e0ff"))
        for m in self.missiles:
            if not m.timer:
                out.append((m.sx + 128, m.sy, 2, "#ffb040"))
        for b in self.bullets:
            out.append((b.sx + 128, b.sy, 3, "#ffffff"))
        if self.options:
            for slot in range(3):
                x, y = self.option(slot)
                out.append((x + 128, y, 4, "#4080c0"))
        if self.ship != "dead":
            out.append((self.sx + 128, self.sy, 7, "#60a0ff"))
        return out

    def result(self) -> dict:
        return self.ctx.result(
            bosses=self.stage,
            cleared=self.cleared,
            time=format_time(self.time),
            frames=self.time,
        )


def format_time(frames: int) -> str:
    if frames >= TIME_MAX:
        return "9:59.99"
    return f"{frames // 3600}:{(frames % 3600) // 60:02d}.{(frames % 60) * 100 // 60:02d}"


def play(ctx: festival.Context) -> dict:
    ctx.speaker = 8
    ctx.say(festival.Bank(ctx.image, BANK_PATH, GROUPS, KINDS), 0)
    return festival.run(ctx, TwinBee(ctx))
