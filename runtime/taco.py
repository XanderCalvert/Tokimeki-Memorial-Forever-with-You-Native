"""Rev 4 TACO shooter from TACO.EXN.

Confirmed on the local Rev 4 dump: `0x80132000` dispatches the TACO states
through `0x8015D410`. GAME START leads through three stages (`0x80138250`,
`0x80138420`, `0x80138650`) and three bosses (`0x801480B0`, `0x80148FE0`,
`0x80149F90`). The player has 18000 frames and a 255-point shield. Enemies
live in records 16 to 62, and boss parts reuse those records with poses
read from the `TACO/*_MTX.NBN` files. Hits at `0x8013BA94` score from
`0x8015F514`, or a flat value on each boss. The tally at `0x80138AFC` adds
the round, time, bomb and shield bonuses and caps the total at 9999999.

Possible: missile targeting `0x801407D4` compares an unset stack value, so
the first eligible target is taken. Boss 2 movement `0x801536BC` reads a
register left by the previous call, which is taken as the last head index.

The port opens on the menu and ends after the ranking screen. The intro,
title, attract mode, and the OPERATIONS tutorial are left out; OPERATIONS
shows the keyboard controls instead. The ranking lasts for one session.
"""
from __future__ import annotations

import festival
import tama

POSE_BASE = 0x801E0000
POSE_FILES = ("/CDROM/TACO/BS01_MTX.NBN", "/CDROM/TACO/DRA_MTX.NBN", "/CDROM/TACO/TAKO_MTX.NBN")

MENU = (0x8015D640, 0x8015D64C, 0x8015D658, 0x8015D664, 0x8015D670)
OPTION_TITLE = 0x8015D6C0
OPTION_ROWS = (0x8015D6C8, 0x8015D6D4, 0x8015D6E0, 0x8015D6EC, 0x8015D6F8)
OPTION_VALUES = (
    (0x8015D700, 0x8015D704),
    (0x8015D708, 0x8015D710, 0x8015D718),
    (0x8015D720, 0x8015D724, 0x8015D728),
    (0x8015D72C, 0x8015D730, 0x8015D734),
)
RANK_TITLE = 0x8015D7C0
RANK_ROWS = (0x8015D7D0, 0x8015D7D4, 0x8015D7D8)
RANK_NAMES = (0x8015D554, 0x8015D558, 0x8015D55C)
RANK_SCORES = (0x2EA694, 0x1F6454, 0x102214)
BANNERS = {11: 0x8015D890, 12: 0x8015DC20, 21: 0x8015D8A0, 22: 0x8015DC30, 31: 0x8015D8B0, 32: 0x8015DC40}
TALLY = (0x8015D8F8, 0x8015D8E8, 0x8015D8D8, 0x8015D8C8, 0x8015D8C0)
ENDINGS = (0x8015D9B0, 0x8015D9C4, 0x8015D9D0)
HUD_SCORE, HUD_TIME = 0x8015DA90, 0x8015DA98
WHEEL = 0x8015F4C0
BLANK_NAME = 0x8015D980
NAME_ERASE = 0x8015D994

SCORES = 0x8015F514
DAMAGE = 0x8015F558
KIND_NODES = 0x80161E30
KIND_SCALE = 0x80161EB4
KIND_RADIUS = 0x80161ED8
STEP12_VEL = 0x80160490
STEP12_SPIN = 0x801604B8
EMIT_POS = 0x801604EC
EMIT_ROT = 0x801604F4
RSQRT = 0x800DE244
ROT_TABLE = 0x800DE3D0

BOSS_SCORE = {12: 400, 22: 200, 32: 800}
BOSSES = {
    12: dict(file=0, keys=0x8015F850, modes=0x8015F940, nodes=30, parts=11, kind=0x8015FA54,
             radius=0x8015FA60, hp=0x8015FA78, offset=0x8015FA90, stride=2),
    22: dict(file=1, keys=0x8015FAF0, modes=0x8015FC08, nodes=35, parts=12, kind=0x8015FCB8,
             radius=0x8015FCC4, hp=0x8015FCD0, offset=0x8015FCE8, stride=1),
    32: dict(file=2, keys=0x8015FD20, modes=0x8015FE28, nodes=33, parts=11, kind=0x8015FEA4,
             radius=0x8015FEB0, hp=0x8015FEBC, offset=0x8015FED4, stride=1),
}
REST_KEYS, REST_MODES = 0x8015FF00, 0x8015FFF0
INTRO_KEYS = 0x801E5BD0
STEP_KEYS, LINE_KEYS, STAGE_KEYS, CUT_KEYS = 0x8016002C, 0x80160050, 0x801600B8, 0x801600D0
HEAD_KEYS, TAIL_KEYS, TAIL_INIT = 0x80160400, 0x80160454, 0x8015FCA4
ARM_KEYS = 0x8016025C

DROPS = {
    16: (6,), 32: (7,), 48: (0,), 64: (1,), 80: (2,), 96: (3,), 112: (4,), 128: (5,),
    208: (6, 6, 6, 6, 6), 224: (0, 1, 7), 240: (6, 6, 7, 2, 0, 1, 5, 3, 4),
}
BONUSES = (100, 200, 400, 800, 1600, 3200, 6400, 57300)

PAD_START = 0x800
PAD_L2, PAD_R2, PAD_L1, PAD_R1 = 1, 2, 4, 8
SHOT_BUTTONS = (festival.PAD_CIRCLE, festival.PAD_CROSS, festival.PAD_SQUARE)
BOMB_BUTTONS = (festival.PAD_CROSS, festival.PAD_SQUARE, festival.PAD_CIRCLE)
ROLL_BUTTONS = ((5, 10), (4, 8), (1, 2))
BUTTON_NAMES = {"@": "Circle", "*": "Cross", "#": "Square"}

TIME_START = 18000
SCORE_MAX = 9999999
ZERO = (0, 0, 0, 0)

INTRO = (
    (0, 100, 0, 50, 100), (200, 240, 2, 50, 100), (240, 280, 3, 50, 100), (280, 320, 4, 50, 100),
    (320, 340, 5, 50, 90), (340, 370, 6, 50, 80), (370, 400, 7, 50, 70), (400, 420, 8, 50, 60),
    (420, 440, 9, 50, 50), (440, 450, 10, 30, 30), (450, 470, 11, 20, 20), (470, 500, 12, 10, 10),
    (501, 515, 13, 5, 5), (555, 570, 15, 5, 100), (570, 615, 13, 5, 100), (615, 649, 16, 20, 200),
)
SWEEP = (
    (5, 150, 0, 0), (10, 120, -30, -200), (15, 80, -30, -200), (20, -80, -30, -200),
    (25, -120, -30, -200), (35, -150, 0, 0), (40, -120, 30, 200), (45, -80, 30, 200),
    (50, 80, 30, 200), (55, 120, 30, 200), (60, 150, 0, 0),
)
DRIFT = (
    (0, 10, 18, 0), (10, 20, 18, -12), (20, 30, 18, -13), (32, 42, -18, 20), (42, 52, -18, 15),
    (52, 72, -18, 0), (72, 82, -18, -12), (82, 92, -18, -13), (94, 104, 18, 20),
    (104, 114, 18, 15), (114, 124, 18, 0),
)
LINE_NODES = tuple(range(1, 6)) + tuple(range(19, 28)) + tuple(range(7, 17)) + (29, 30)
STAGE_NODES = (18, 25, 26, 8, 4, 5)
CUT_NODES = (1, 2, 3, 4, 5, 25, 26, 27, 29, 30, 8, 21, 22)
STEP_POSE = ((0, 4, 1), (4, 8, 2), (12, 22, 3), (24, 28, 1), (32, 42, 4), (46, 50, 2))
TAIL_POSE = ((8, 1), (16, 2), (24, 3), (32, 4), (40, 5), (46, 6))


def s16(value: int) -> int:
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def cdiv(numer: int, denom: int) -> int:
    quotient = abs(numer) // abs(denom)
    return -quotient if (numer < 0) != (denom < 0) else quotient


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def pick(table, value: int):
    for low, high, *rest in table:
        if low <= value < high:
            return rest
    return None


class Actor:
    __slots__ = ("on", "mode", "state", "rx", "ry", "rz", "arg", "sx", "sy", "sz", "aux",
                 "x", "y", "z", "t", "a", "b", "c", "d", "r", "hp", "kind", "flags")

    def __init__(self):
        self.flags = 0
        self.reset()

    def reset(self) -> None:
        self.on = self.mode = self.state = 0
        self.rx = self.ry = self.rz = self.arg = 0
        self.sx = self.sy = self.sz = 4096
        self.aux = self.x = self.y = self.z = self.t = 0
        self.a = self.b = self.c = self.d = 0
        self.r = 0
        self.hp = 1
        self.kind = 0

    def wrap(self) -> None:
        self.x, self.y, self.z = s16(self.x), s16(self.y), s16(self.z)

    @property
    def pos(self) -> tuple:
        return (self.x, self.y, self.z)

    @property
    def live(self) -> bool:
        return bool(self.on & 0x80 and self.flags & 1 and self.hp and self.r)


class Shot:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "sel", "t", "flags")

    def __init__(self):
        self.x = self.y = self.z = self.vx = self.vy = self.vz = 0
        self.sel = self.t = self.flags = 0

    def set(self, flags, x, y, z, vx=0, vy=0, vz=0) -> None:
        self.flags = flags
        self.x, self.y, self.z = s16(x), s16(y), s16(z)
        self.vx, self.vy, self.vz = s16(vx), s16(vy), s16(vz)
        self.t = 0

    def move(self) -> None:
        self.x, self.y, self.z = s16(self.x + self.vx), s16(self.y + self.vy), s16(self.z + self.vz)

    @property
    def on(self) -> bool:
        return bool(self.flags & 0x80)


def pool() -> list[Shot]:
    return [Shot() for _ in range(16)]


def free(shots: list[Shot]):
    for index, shot in enumerate(shots):
        if not shot.on:
            return index, shot
    return None, None


def clear(shots: list[Shot]) -> None:
    for shot in shots:
        shot.flags = 0


class Taco:
    title = "TACO"
    controls = ("Arrows move. C or Space shoots and confirms. X drops a bomb. "
                "Q and E roll (A and D with the R2-L2 option). Enter ends the run.")
    keys = {"q": PAD_L1, "e": PAD_R1, "a": PAD_L2, "d": PAD_R2, "Return": PAD_START}
    width, height = 320, 240

    def __init__(self, ctx: festival.Context):
        self.ctx = ctx
        self.ov = festival.load_overlay(ctx.image, "TACO")
        ov = self.ov
        self.sine = tama.load_rsin_table(ctx.image)
        self.rsqrt = ctx.exe.table("h", RSQRT, 192)
        self.rot = ctx.exe.table("h", ROT_TABLE, 0x2000)
        self.scores = ov.table("I", SCORES, 17)
        self.damage = ov.table("B", DAMAGE, 9)
        self.kind_nodes = ov.table("B", KIND_NODES, 17)
        self.kind_scale = ov.table("h", KIND_SCALE, 17)
        self.kind_radius = ov.table("B", KIND_RADIUS, 17)
        vel = ov.table("i", STEP12_VEL, 10)
        self.step12 = [(vel[i * 2], vel[i * 2 + 1]) for i in range(5)]
        self.step12_spin = ov.table("i", STEP12_SPIN, 5)
        self.emit_pos = tuple(ov.table("h", EMIT_POS, 4))
        self.emit_rot = tuple(ov.table("h", EMIT_ROT, 4))
        self.wheel = ov.data[ov.at(WHEEL, 40):ov.at(WHEEL, 40) + 40].decode("ascii")
        self.poses = [festival.Blob(ctx.image.read_file(path), POSE_BASE, path) for path in POSE_FILES]
        self.labels: dict[int, dict] = {}
        self.seed = ctx.seed & 0xFFFFFFFF
        self.frame = 0
        self.held = 0
        self.pad = self.trig = 0
        self.finished = False
        self.played = False
        self.cursor = 0
        self.option_row = 0
        self.options = [0, 0, 0, 0]
        self.ranks = [[score, list(ov.text(name))] for score, name in zip(RANK_SCORES, RANK_NAMES)]
        self.actors = [Actor() for _ in range(79)]
        self.player, self.wing = self.actors[0], self.actors[8]
        self.enemies = self.actors[16:63]
        self.score = self.round = self.time = 0
        self.bonus = self.bonus_t = 0
        self.ending = ""
        self.tally = [0] * 5
        self.boss = None
        self.shots = [pool(), pool()]
        self.missiles = [pool(), pool()]
        self.bullets, self.items, self.bombs = pool(), pool(), pool()
        self.burst = self.burst_t = 0
        self.mode = 3
        self.go(3)

    # Helpers

    def text(self, address: int) -> str:
        line = self.labels.get(address)
        if line is None:
            line = self.labels[address] = festival.resolve(self.ov, address, self.ctx.dictionary)
        return line["text"]

    def note(self, address: int) -> str:
        self.text(address)
        line = self.labels[address]
        if line not in self.ctx.lines:
            self.ctx.lines.append(line)
        return line["text"]

    def srand(self, value: int) -> None:
        self.seed = value & 0xFFFFFFFF

    def rand(self) -> int:
        self.seed = (self.seed * 0x41C64E6D + 0x3039) & 0xFFFFFFFF
        return (self.seed >> 16) & 0x7FFF

    def sin(self, angle: int) -> int:
        return tama.rsin(self.sine, angle)

    def cos(self, angle: int) -> int:
        return tama.rcos(self.sine, angle)

    def normalize(self, x: int, y: int, z: int) -> tuple[int, int, int, int]:
        x, y, z = s16(x), s16(y), s16(z)
        mag = x * x + y * y + z * z
        if not mag:
            return 0, 0, 0, 0
        lead = (32 - mag.bit_length()) & ~1
        shift = (31 - lead) >> 1
        index = (mag << (lead - 24)) if lead >= 24 else (mag >> (24 - lead))
        scale = self.rsqrt[index - 0x40]
        return (x * scale) >> shift, (y * scale) >> shift, (z * scale) >> shift, mag

    def add_score(self, value: int) -> None:
        self.score = min(SCORE_MAX, self.score + value)

    def go(self, mode: int) -> None:
        self.mode = mode
        self.sub = 0
        self.clock = 0
        self.count = 0
        self.phase_mode = 0

    def advance(self) -> None:
        self.sub += 1
        self.count = 0
        self.phase_mode = 0

    # Frame

    def tick(self, pad: int) -> None:
        if self.finished:
            return
        self.pad = pad
        self.trig = pad & ~self.held
        self.held = pad
        self.frame += 1
        self.clock += 1
        mode = self.mode
        if mode in BANNERS:
            self.stage()
            if self.bonus_t:
                self.bonus_t -= 1
            self.play()
            self.check_end()
        elif mode == 3:
            self.menu()
        elif mode == 4:
            self.option_menu()
        elif mode == 5:
            if self.trig & festival.PAD_CIRCLE or self.pad & festival.PAD_CROSS:
                self.leave()
        elif mode == 7:
            if self.trig & festival.PAD_CROSS:
                self.go(3)
        elif mode == 45:
            if self.trig:
                self.make_tally()
        elif mode == 8:
            self.reveal()
        elif mode == 9:
            self.name_entry()

    def leave(self) -> None:
        if self.played:
            self.finished = True
        else:
            self.go(3)

    def menu(self) -> None:
        if self.sub:
            self.count += 1
            if self.count >= 65:
                target = (11, 4, 5, 7, 46)[self.cursor]
                if target == 11:
                    self.start()
                elif target == 46:
                    self.finished = True
                else:
                    self.option_row = 0
                    self.go(target)
            return
        if self.trig & festival.PAD_UP:
            self.cursor = (self.cursor - 1) % 5
        if self.trig & festival.PAD_DOWN:
            self.cursor = (self.cursor + 1) % 5
        if self.trig & (festival.PAD_CIRCLE | PAD_START):
            self.note(MENU[self.cursor])
            self.advance()

    def option_menu(self) -> None:
        if self.trig & festival.PAD_UP:
            self.option_row = (self.option_row - 1) % 5
        if self.trig & festival.PAD_DOWN:
            self.option_row = (self.option_row + 1) % 5
        row = self.option_row
        if row == 4:
            if self.trig & festival.PAD_CIRCLE:
                self.go(3)
                return
        else:
            size = len(OPTION_VALUES[row])
            if self.trig & (festival.PAD_RIGHT | festival.PAD_CIRCLE):
                self.options[row] = (self.options[row] + 1) % size
            if self.trig & festival.PAD_LEFT:
                self.options[row] = (self.options[row] - 1) % size
        if self.trig & (festival.PAD_CROSS | PAD_START):
            self.go(3)

    def start(self) -> None:
        self.played = True
        self.score = self.round = 0
        self.time = TIME_START
        for actor in self.actors:
            actor.reset()
        self.shots = [pool(), pool()]
        self.missiles = [pool(), pool()]
        self.bullets, self.items, self.bombs = pool(), pool(), pool()
        self.burst = self.burst_t = self.bonus_t = 0
        for ship in (self.player, self.wing):
            ship.on = 0x80
            ship.sx = ship.sy = ship.sz = 1024
            ship.aux = ship.d = -1
            ship.hp = 255
        p = self.player
        p.a, p.b, p.c = 4, 3, 0
        self.reset_ships()
        self.enter(11)

    def enter(self, mode: int) -> None:
        self.go(mode)
        self.note(BANNERS[mode])

    def reset_ships(self) -> None:
        for ship in (self.player, self.wing):
            ship.x, ship.y, ship.z = 0, 0, 2048
            ship.mode = 0
            ship.rz = 0
        self.player.state = 0

    def clear_weapons(self) -> None:
        self.burst = self.burst_t = 0
        for shots in (*self.shots, *self.missiles, self.bombs):
            clear(shots)

    def check_end(self) -> None:
        if self.round < 3:
            self.time -= 1
        if self.time == 0 or self.trig & PAD_START or self.player.hp == 0:
            self.go(45)
        if self.mode == 45:
            index = 0 if self.round >= 3 else 1 if self.time == 0 else 2
            self.ending = self.note(ENDINGS[index])

    # Stages

    def stage(self) -> None:
        mode = self.mode
        if mode in BOSSES:
            {12: self.boss_one, 22: self.boss_two, 32: self.boss_three}[mode]()
            return
        if self.sub == 0:
            self.boss = None
            if mode != 11:
                self.reset_ships()
                self.clear_weapons()
            self.clear_pool()
            self.advance()
        elif self.sub == 1:
            {11: self.waves_one, 21: self.waves_two, 31: self.waves_three}[mode]()
        else:
            if mode != 11:
                self.clear_pool()
            self.enter(mode + 1)

    def clear_pool(self) -> None:
        self.nodes = 0
        for actor in self.enemies:
            actor.reset()
            actor.kind = 1
        self.wave_t = self.wave = self.sub_t = self.subwave = self.emit_mode = 0

    def next_wave(self) -> None:
        self.wave_t = 0
        self.wave += 1
        self.emit_mode = 0

    def next_sub(self) -> None:
        self.sub_t = 0
        self.subwave += 1

    def owned(self, kind: int) -> int:
        count = 0
        for e in self.enemies:
            if e.hp and not e.on & 0x80:
                e.hp = 0
            if e.hp and (kind == 255 or e.kind == kind):
                count += 1
        return count

    def alive(self) -> int:
        return sum(1 for e in self.enemies if e.on & 0x80)

    def waves_one(self) -> None:
        self.wave_t += 1
        self.run_actors()
        w, t = self.wave, self.wave_t
        if w == 0:
            if t < 2100 and t % 7 == 0:
                self.spawn_rock()
            if t < 1200 and t % 50 == 0:
                self.spawn_group(0)
            if 601 <= t < 1800 and not self.owned(4):
                self.spawn_column()
            if t >= 1801:
                self.next_wave()
        elif w == 1:
            self.srand(t)
            self.boss_slot = self.spawn(6, 6, ZERO, ZERO, (-256, 2048, 0, 0), 255, 240)
            self.next_wave()
        elif w == 2:
            if t < 600 and t % 7 == 0:
                self.spawn_rock()
            if t < 300 and not self.owned(4):
                self.spawn_column()
            if t >= 481 and t % 110 == 0:
                self.spawn_group(1)
            if t >= 301 and t % 120 == 0:
                self.spawn_scatter()
            if not self.owned(6):
                self.next_wave()
            if self.boss_slot >= 0 and self.actors[self.boss_slot].state == 2:
                self.next_wave()
        elif w == 3:
            for e in self.enemies:
                e.hp = 0
            self.next_wave()
        elif w == 4:
            self.wave_t += 2
            if self.wave_t >= 128:
                self.next_wave()
        elif w == 5:
            self.wave_t += 3
            if self.wave_t >= 128:
                self.clear_pool()
                self.advance()

    def waves_two(self) -> None:
        self.wave_t += 1
        self.sub_t += 1
        self.run_actors()
        if self.wave < 12:
            s = self.subwave
            if s == 0:
                if self.sub_t == 1:
                    self.srand(self.wave_t)
                    self.spawn(14, 21, ZERO, self.emit_pos, (0, 1024, 0, 0), 16, 224)
                if not self.owned(14):
                    self.next_sub()
            elif s == 1 or (s in (2, 3) and not self.owned(10)):
                self.emit_scatter()
                self.next_sub()
            elif s == 4 or (s in (5, 6) and not self.owned(11)):
                self.spawn_random()
                self.next_sub()
            elif s in (7, 8):
                self.next_sub()
            elif s == 9:
                self.next_sub()
                self.subwave = 0
        w = self.wave
        if w < 12:
            k = w % 6
            if k in (0, 1, 3):
                if self.wave_t >= 43 and not self.owned(8):
                    self.next_wave()
                t = self.wave_t
                if 2 <= t <= 42 and (t - 2) % 8 == 0:
                    right = k == 0 or (k == 3 and ((t - 2) // 8) % 2 == 0)
                    self.emit_side(right)
            elif k == 2:
                if self.wave_t >= 21 and not self.owned(8):
                    self.next_wave()
                if self.wave_t == 5:
                    self.emit_row()
            else:
                if self.wave_t >= 66 and not self.owned(12):
                    self.next_wave()
                if self.wave_t in (5, 35, 65):
                    self.emit_pair()
        elif w == 12:
            if not self.owned(255):
                self.next_wave()
        elif w == 13 and not self.alive():
            self.clear_pool()
            self.advance()

    def waves_three(self) -> None:
        self.wave_t += 1
        self.run_actors()
        w = self.wave
        if self.wave_t % 30 == 0 and w < 6:
            if self.owned(2) < (10 if w < 4 else 3):
                self.spawn_homing()
        if w == 0 or (w <= 3 and not self.owned(3)):
            self.spawn_shock(w)
            self.next_wave()
        elif w == 4:
            if not self.owned(3):
                self.next_wave()
        elif w in (5, 6):
            self.next_wave()
        elif 7 <= w <= 10:
            if not self.alive():
                self.spawn_ring(w - 3)
                self.next_wave()
        elif w == 11:
            if not self.owned(255):
                self.next_wave()
        elif w == 12 and not self.alive():
            self.clear_pool()
            self.advance()

    # Spawning

    def spawn(self, kind, mode, params, pos, rot, hp, flags) -> int:
        slot = next((i for i in range(16, 63) if not self.actors[i].on & 0x80), -1)
        if slot < 0 or 64 - self.nodes < self.kind_nodes[kind]:
            return -1
        self.nodes += self.kind_nodes[kind]
        e = self.actors[slot]
        e.reset()
        e.mode, e.t, e.kind, e.state, e.on = mode, 32767, kind, 1, 0x80
        e.a, e.b, e.c = (s16(v) for v in params[:3])
        e.x, e.y, e.z = (s16(v) for v in pos[:3])
        e.rx, e.ry, e.rz, e.arg = (s16(v) for v in (tuple(rot) + (0,))[:4])
        e.sx = e.sy = e.sz = self.kind_scale[kind]
        e.hp = hp
        e.r = self.kind_radius[kind]
        e.flags = flags | 1
        return slot

    def jitter(self, low: int, high: int) -> int:
        first = self.rand()
        return self.rand() % high + first % low

    def spawn_rock(self) -> None:
        p = self.player
        self.srand(self.wave_t + 123456)
        x = p.x + self.jitter(3000, 5000) - 4000
        y = p.y + self.jitter(1500, 2500) - 2000
        self.rand()
        ry, rz, spin = self.rand() % 4096, self.rand() % 4096, self.rand() % 7
        size = self.rand() % 3
        rot = (size, ry, rz, spin)
        flags = 16 if self.rand() % 3 == 0 else 0
        slot = self.spawn(0, 1, rot, (x, y, -32768), rot, size * 4 + 4, flags)
        if slot >= 0:
            self.actors[slot].r = size + 3

    def spawn_group(self, fixed: int) -> None:
        p = self.player
        self.srand(self.wave_t)
        rot = (0, 2048, 0, 0)
        if not fixed:
            x = p.x + self.jitter(2000, 4000) - 3000
            y = p.y + self.jitter(1500, 2500) - 2000
            z = self.rand() % 20000 + 32768
            speed, turn = self.rand() % 30 + 40, self.rand() % 2
            self.spawn(7, 7, (speed, turn, 0), (x, y, z), rot, 5, 80 if self.wave_t < 240 else 0)
            return
        for x in (0, -1000, 1000):
            speed, turn = self.rand() % 20 + 30, self.rand() % 2
            slot = self.spawn(7, 7, (speed, turn, 0), (x, -900, -26000), rot, 20, 0)
            if slot >= 0:
                self.actors[slot].r = 4

    def spawn_column(self) -> None:
        self.srand(self.wave_t)
        x = self.player.x
        side = 1 if x > 0 else -1
        for index, (delay, y) in enumerate(((0, -700), (20, -900), (20, -500), (40, -1100), (40, -300))):
            flags = 0 if index else (224 if self.subwave % 3 == 0 else 80)
            self.spawn(4, 2, (x, side, y), ZERO, (0, 0, 0, delay), 6, flags)
        self.subwave += 1

    def spawn_scatter(self) -> None:
        p = self.player
        self.srand(self.wave_t)
        x = p.x + self.jitter(150, 250) - 200
        y = p.y + self.jitter(75, 135) - 100
        params, rot = (x, y, -7500), (0, 2048, 0, 0)
        for mode, hp, flags in ((3, 4, 128 if self.subwave % 3 == 0 else 16), (4, 2, 0)):
            slot = self.spawn(5, mode, params, ZERO, rot, hp, flags)
            if slot >= 0:
                self.actors[slot].r = 0
        self.subwave += 1

    def emit_side(self, right: bool) -> None:
        self.srand(self.wave_t + 0x1E240)
        x, arg = (1000, 3) if right else (-1000, 1)
        self.spawn(8, 18, ZERO, (x, 300, -32768), (0, 2048, 0, arg), 4, 0)

    def emit_row(self) -> None:
        self.srand(self.wave_t)
        for arg, (x, z, hp, flags) in enumerate((
            (500, -32768, 4, 16), (250, -30768, 6, 0), (0, -28768, 2, 80),
            (-250, -30768, 6, 0), (-500, -32768, 4, 16),
        )):
            self.spawn(8, 18, ZERO, (x, 300, z), (0, 2048, 0, arg), hp, flags)

    def emit_pair(self) -> None:
        p = self.player
        self.srand(self.wave_t)
        if not self.emit_mode:
            self.emit_mode = 1 if (p.x < 0 and p.y < -700) or (p.x > 0 and p.y > -700) else 2
        for arg in ((17, 0) if self.emit_mode == 1 else (1, 16)):
            self.spawn(12, 17, ZERO, self.emit_pos, (0, 2048, 0, arg), 2, 16)

    def emit_scatter(self) -> None:
        self.srand(self.wave_t)
        x = self.player.x + self.jitter(3000, 5000) - 4000
        y = (self.rand() % 2) * 8000 - 3000
        slot = self.spawn(9, 19, ZERO, (x, y, -10050), (0, 2048, 0, 0), 64, 0)
        self.spawn(10, 20, ZERO, (x, y, -10000), (0, 2048, 0, slot), 64, 128)

    def spawn_random(self) -> None:
        self.srand(self.wave_t)
        x = self.player.x + self.jitter(500, 1500) - 1000
        y = self.jitter(500, 1000) - 1500
        self.spawn(11, 16, ZERO, (x, y, -32768), self.emit_rot, 6, 0)

    def spawn_homing(self) -> None:
        self.srand(self.wave_t)
        x = self.rand() % 1500 + self.rand() % 2500 - 2000
        y = self.rand() % 1000 + self.rand() % 2000 - 2000
        z = self.rand() % 5000 - 25000
        vx, vy = self.rand() % 200 - 100, self.rand() % 200 - 100
        flags = 16 if self.rand() % 5 < 2 else 0
        self.spawn(2, 32, (vx, vy, 0), (x, y, z), self.emit_rot, 4, flags)

    def spawn_shock(self, which: int) -> None:
        self.srand(self.wave_t)
        if which in (0, 2):
            rows = ((7000, -1200, 1024, 8, 0), (7000, -200, 1024, 8, 0),
                    (-7000, -700, 3072, 10, 224 if which == 0 else 0))
        else:
            rows = ((-7000, -1200, 3072, 8, 80 if which == 3 else 0),
                    (-7000, -200, 3072, 8, 80 if which == 1 else 0),
                    (7000, -700, 1024, *((10, 128) if which == 3 else (8, 0))))
        for x, y, ry, hp, flags in rows:
            self.spawn(3, 33, ZERO, (x, y, -20000), (0, ry, 0, 0), hp, flags)

    def spawn_ring(self, count: int) -> None:
        self.srand(self.wave_t)
        self.spawn(13, 35, ZERO, (0, 0, 20000), self.emit_rot, 40, 208)
        for i in range(count):
            flags = (self.rand() % 9) << 4
            self.spawn(13, 34, ZERO, (0, 0, 20000), (0, 2048, 0, i * 4096 // count), 20, flags)

    # Enemies

    def exit(self, e: Actor) -> None:
        self.nodes -= self.kind_nodes[e.kind]
        e.on = 0
        e.kind = 0

    def run_actors(self) -> None:
        for slot in range(16, 63):
            e = self.actors[slot]
            if not e.on & 0x80:
                continue
            if e.t == 32767:
                e.t = 0
            if not e.hp and e.mode != 255:
                e.t, e.state, e.mode = 0, 2, 255
                for kind in DROPS.get(e.flags & 0xF0, ()):
                    self.drop(e, kind)
            step = self.STEPS.get(e.mode)
            if step:
                step(self, e, slot)
                e.wrap()
            e.t = s16(e.t + 1)

    def chase(self, e: Actor, div: int, ox: int = 0, oy: int = 0) -> None:
        p = self.player
        e.x += cdiv(p.x + ox - e.x, div)
        e.y += cdiv(p.y + oy - e.y, div)

    def step_rock(self, e, slot):
        e.z = s16(e.z + 256)
        e.sx = e.sy = e.sz = (e.a << 9) + 512
        if e.arg < 6:
            name = ("rx", "ry", "rz")[e.arg % 3]
            setattr(e, name, s16(getattr(e, name) + (50 if e.arg < 3 else 99)))
        if e.z >= 4097:
            self.exit(e)

    def step_column(self, e, slot):
        angle = (e.t - e.arg) * 7
        e.z = (-self.sin(angle) * 15000) >> 12
        e.x = ((self.cos(angle) << 11) >> 12) * e.b + e.a
        e.y = e.c
        e.rx = 0
        e.ry, e.rz = (angle, 3072) if e.b == 1 else (4096 - angle, 1024)
        if angle >= 2561:
            self.exit(e)

    def spiral(self, e, offset):
        size = 1000 - e.t * 10
        e.x = ((self.sin(e.t * 60 + offset) * size) >> 13) + e.a
        e.y = ((self.cos(e.t * 60 + offset) * size) >> 13) + e.b
        e.z = e.c

    def step_spiral(self, e, slot):
        self.spiral(e, 0)
        if e.t >= 101:
            e.r, e.mode, e.t, e.b = self.kind_radius[5], 5, 0, 0

    def step_spiral2(self, e, slot):
        self.spiral(e, 2048)
        if e.t >= 101:
            self.exit(e)

    def step_turret(self, e, slot):
        if e.b == 0:
            if e.t % 7 == 0:
                self.fire_at(e.pos, 256, 192)
            if e.t == 60:
                e.a = 1 if self.player.x < e.a else -1
                e.t = 0
                e.b += 1
        elif e.b == 1:
            e.ry = s16(e.ry + e.a * 50)
            if e.t >= 41:
                e.b += 1
        elif e.b == 2:
            e.z = s16(e.z - 800)
            if e.z < -30000:
                self.exit(e)

    def step_carrier(self, e, slot):
        if e.a == 0:
            e.x, e.y, e.z = 0, -500, -32768
            e.sx = e.sy = e.sz = 1
            e.r = 0
            e.a += 1
        elif e.a == 1:
            e.sx = e.sy = e.sz = s16((e.t * 5) << 2)
            if e.t >= 501:
                e.a += 1
        elif e.a == 2:
            e.z += 50
            if e.z >= -24999:
                e.a += 1
        elif e.a == 3:
            e.r = 32

    def step_diver(self, e, slot):
        e.z = s16(e.z + 250)
        self.chase(e, e.a)
        e.rz = s16(e.rz + (200 if e.b == 0 else -200))
        if e.z >= 2001:
            self.exit(e)

    def step_flyer(self, e, slot):
        if e.t % 60 == 0:
            self.fire_at(e.pos, 128, 0)
        e.y += s16(((self.sin(e.t << 6) * 5) << 2) >> 12)
        e.z = s16(e.z + 150)
        if e.z >= 4097:
            self.exit(e)

    def step_orbit(self, e, slot):
        if e.a == 0:
            e.x = -6000 if e.arg & 1 else 6000
            e.y = -2200 if e.arg & 0x10 else 800
            e.z = 0
            e.a += 1
        elif e.a == 1:
            e.x = e.t * 30 - 6000 if e.arg & 1 else 6000 - e.t * 30
            e.y = e.t * 5 - 2200 if e.arg & 0x10 else 800 - e.t * 5
            e.z = -e.t * 30
            if e.t >= 201:
                e.t = 0
                e.a += 1
        elif e.a == 2:
            k, turn = {0: (-500, 20), 1: (-500, -20), 16: (500, -20), 17: (500, 20)}[e.arg]
            angle = e.t * turn
            e.x = (self.sin(angle) * k) >> 12
            e.y = ((self.cos(angle) * -k) >> 12) - 700
            if e.t % 20 == 0:
                self.fire_at(e.pos, 256, 192)
            if e.t >= 410:
                e.a += 1
        elif e.a == 3:
            for other in self.enemies:
                if other.kind == 12:
                    other.mode = 254
            e.mode = 254

    def step_spread(self, e, slot):
        vx, vy = self.step12[e.arg]
        if e.a == 0:
            e.z += 256
            if e.z >= -7499:
                e.t = 0
                e.a += 1
        elif e.a == 1:
            e.x += cdiv(vx * e.t, 16)
            e.y += cdiv(vy * e.t, 16)
            e.z += cdiv(4096 - e.t * 256, 16)
            e.rx += 64
            e.ry = s16(e.ry + self.step12_spin[e.arg])
            if e.t % 20 == 0:
                self.fire_at(e.pos, 128, 192)
            if e.rx >= 1024:
                e.a += 1
        elif e.a == 2:
            e.x += vx
            e.y += vy
            if e.y < -4000 or e.x < -6000 or e.x > 6000:
                self.exit(e)

    def step_stalk(self, e, slot):
        if e.a == 0:
            self.chase(e, 10)
            e.z = -10050
            if e.t >= 61:
                e.a, e.t = 1, 0
        elif e.a == 1:
            if e.t >= 61:
                e.a += 1
        elif e.a == 2:
            e.mode = 254

    def step_stalk2(self, e, slot):
        if e.a == 0:
            self.chase(e, 10)
            e.z = -10000
            if e.t >= 61:
                e.a, e.t = 1, 0
        elif e.a == 1:
            if e.t >= 91:
                e.a, e.t = 2, 0
        elif e.a == 2:
            e.ry = 2048 - e.t * 64
            if e.ry <= 0:
                e.a, e.t = 3, 0
        elif e.a == 3:
            e.mode = 253

    def step_mother(self, e, slot):
        e.x, e.y, e.z = 7000 - e.t * 20, -1700, -20000
        if e.x < -7000:
            self.exit(e)
        if e.x in (-800, 800):
            self.srand(self.wave_t)
            self.spawn(15, 22, ZERO, e.pos, self.emit_rot, 4, 208)
        if e.x == 0:
            self.srand(self.wave_t)
            flags = 112 if self.rand() & 1 else 96
            self.spawn(16, 22, ZERO, e.pos, self.emit_rot, 8, flags)

    def step_dropper(self, e, slot):
        if e.t % 20 == 0:
            self.fire_at(e.pos, 128, 128)
        e.y += 32
        if e.y >= 1025:
            e.mode = 254
        if e.a == 0:
            e.a += 1

    def step_homing(self, e, slot):
        e.x -= (cdiv(e.z * 32, 25000) * self.cos(e.t * 32)) >> 12
        e.y -= (cdiv(e.z * 16, 25000) * self.sin(e.t * 128)) >> 12
        if e.t >= 301:
            e.z = s16(e.z + 256)
            self.chase(e, 10, e.a, e.b)
        if e.z >= 4097:
            self.exit(e)

    def step_shock(self, e, slot):
        e.x += cdiv(-e.x, 50)
        if e.t >= 181:
            e.t = 0
        if e.t % 10 or abs(e.x) >= 1000:
            return
        if e.y == -1200 and e.t < 60:
            self.fire_at(e.pos, 384, 192)
        elif e.y == -700 and 61 <= e.t < 120:
            self.fire_at(e.pos, 384, 130)
        elif e.y == -200 and e.t >= 121:
            self.fire_at(e.pos, 384, 192)

    def grow(self, e) -> None:
        e.sy = s16(e.t << 9)
        e.r = (e.t * 22 // 32) & 0xFF
        if e.sy >= e.sx:
            e.a, e.t = e.a + 1, 0

    def shrink(self, e) -> None:
        e.sy = s16((16 - e.t) << 9)
        e.r = (16 - e.t) & 0xFF
        if e.sy <= 0:
            self.exit(e)

    def ring_at(self, e) -> None:
        e.x = (self.sin(e.arg) * 1000) >> 12
        e.y = ((self.cos(e.arg) * 1000) >> 12) - 700

    def step_ring(self, e, slot):
        if e.a == 0:
            self.ring_at(e)
            e.z, e.sy, e.a = -20000, 1, 1
        elif e.a == 1:
            self.grow(e)
        elif e.a == 2:
            self.ring_at(e)
            e.arg = s16(e.arg + 32)
            if e.t >= 601:
                e.a, e.t = 3, 0
        elif e.a == 3:
            self.shrink(e)

    def step_core(self, e, slot):
        if e.a == 0:
            e.x, e.y, e.z, e.sy, e.a = 0, -700, -20000, 1, 1
        elif e.a == 1:
            self.grow(e)
        elif e.a == 2:
            if e.t % 15 == 0:
                self.fire_at(e.pos, 256, 194)
            if e.t >= 601:
                e.a, e.t = 3, 0
        elif e.a == 3:
            self.shrink(e)

    def step_retreat(self, e, slot):
        e.z = s16(e.z - 250)
        if e.z < -30000:
            self.exit(e)

    def step_rush(self, e, slot):
        e.z = s16(e.z + 256)
        if e.z >= 4097:
            self.exit(e)

    def step_dying(self, e, slot):
        if e.t == 0:
            self.srand(self.wave_t + slot)
            e.on = 144
            if e.kind != 6:
                e.a, e.b, e.c = self.rand() % 40 - 20, self.rand() % 10 + 10, self.rand() % 10 + 10
                e.arg = self.rand() % 6
            else:
                e.a, e.b, e.c = self.rand() % 10 - 5, self.rand() % 2 + 2, self.rand() % 2 + 2
        if e.kind != 6:
            if 0 <= e.arg < 6:
                name = ("rx", "ry", "rz")[e.arg % 3]
                setattr(e, name, s16(getattr(e, name) + (16 if e.arg < 3 else -16)))
        else:
            if e.t % 3 == 0:
                self.srand(self.wave_t + slot)
                self.rand()
                self.rand()
            e.rx, e.rz = s16(e.rx + 2), s16(e.rz + 2)
        if e.t >= 61:
            self.exit(e)

    STEPS = {
        1: step_rock, 2: step_column, 3: step_spiral, 4: step_spiral2, 5: step_turret,
        6: step_carrier, 7: step_diver, 16: step_flyer, 17: step_orbit, 18: step_spread,
        19: step_stalk, 20: step_stalk2, 21: step_mother, 22: step_dropper, 32: step_homing,
        33: step_shock, 34: step_ring, 35: step_core, 253: step_retreat, 254: step_rush,
        255: step_dying,
    }

    # Player

    def play(self) -> None:
        p = self.player
        flags = 0
        if not p.mode & 0x40:
            self.steer()
            self.step_wing()
            for side in (0, 1):
                self.step_missiles(side)
            for side in (0, 1):
                self.step_shots(side)
            auto, _, shot, bomb = self.options
            button = SHOT_BUTTONS[shot]
            if auto:
                if self.pad & button and not self.frame & 3:
                    flags |= 0x20
            elif self.trig & button:
                flags |= 0x20
            if self.trig & BOMB_BUTTONS[bomb]:
                flags |= 0x40
            if flags & 0x20:
                self.shoot(0)
        self.bomb(flags)
        self.collide()
        self.rand()
        self.rand()
        for b in self.bullets:
            b.t = (b.t + 1) & 0xFF
            if b.t == 255 or b.z >= 10001:
                b.flags = 0
            if b.on:
                b.move()
        self.collect()
        self.step_items()

    def steer(self) -> None:
        p, pad = self.player, self.pad
        speed = 45 if pad & 0xA000 and pad & 0x5000 else 32
        if pad & festival.PAD_LEFT:
            p.x += cdiv(speed * (4096 - p.x), 2048) if p.x >= 2049 else speed
        if pad & festival.PAD_RIGHT:
            p.x += cdiv(speed * (-4096 - p.x), 2048) if p.x < -2048 else -speed
        if pad & festival.PAD_UP:
            p.y += cdiv(speed * (-2048 - p.y), 256) if p.y < -1792 else -speed
        if pad & festival.PAD_DOWN:
            p.y += cdiv(speed * (384 - p.y), 256) if p.y >= 129 else speed
        p.x, p.y = clamp(p.x, -4096, 4096), clamp(p.y, -2048, 384)
        if not p.state:
            for mask, mode in zip(ROLL_BUTTONS[self.options[1]], (129, 130)):
                if self.trig & mask:
                    self.wing.mode = (self.wing.mode + 1) & 0xFF
                    p.mode, p.state = mode, 127
        for bit, sign in ((1, 1), (2, -1)):
            if not p.mode & bit:
                continue
            c = p.state
            p.rz = s16(p.rz + sign * c)
            p.x += sign * 8
            if c < 15:
                angle = p.rz & 0xFFF
                if (sign > 0 and angle >= 4065) or (sign < 0 and angle < 31):
                    p.state = p.rz = p.mode = 0
            else:
                p.state = c - 1
                if p.state < 64:
                    p.mode &= 0x7F
        if p.mode & 4:
            flash = p.t
            p.t -= 1
            if flash == 0:
                p.mode &= 0xFB

    def step_wing(self) -> None:
        p, w = self.player, self.wing
        targets = [e for e in self.actors[16:64] if e.on & 0x80 and e.flags & 1 and e.kind != 14]
        w.on, w.flags, w.r = 0x80, 1, 2
        if targets and not self.frame & 7:
            self.shoot(1)
        if len(targets) < 8:
            nx, ny, _, mag = self.normalize(p.x - w.x, p.y - w.y, 0)
            if w.mode > 9:
                w.mode = 0
            if w.mode in (0, 2, 4):
                w.mode += 1
            if w.mode == 1 and mag > 0x10000:
                w.x += cdiv(nx, 103)
                w.y += cdiv(ny, 103)
            elif w.mode == 3 and mag > 0x10000:
                w.x += cdiv(ny, 103)
                w.y += cdiv(nx, 103)
            elif w.mode == 5:
                nx, ny, _, mag = self.normalize(p.x - w.x, p.y - w.y + 128, 0)
                if mag > 1600:
                    w.x += cdiv(ny, 103)
                    w.y += cdiv(nx, 103)
            if w.mode == 6:
                w.on = 144
                w.a, w.b = 3 - (self.rand() & 7), 3 - (self.rand() & 7)
                w.mode += 1
            if w.mode == 7:
                if p.z + 33 < w.z:
                    w.c = -32
                if w.z < 41:
                    w.c = 32
            if w.mode == 8:
                w.on = 144
                nx, ny, nz, _ = self.normalize(*(15 - (self.rand() & 0x1F) for _ in range(3)))
                w.a, w.b, w.c = cdiv(nx, 103), cdiv(ny, 103), cdiv(nz, 103)
                w.mode += 1
            if w.mode == 9 and not self.rand() & 0x7F:
                w.mode = 8
        else:
            e = targets[0]
            nx, ny, _, _ = self.normalize(e.x - w.x, e.y - w.y, 0)
            w.x += cdiv(nx, 103)
            w.y += cdiv(ny, 103)
        w.z = s16(w.z + w.c)
        w.x, w.y = clamp(w.x, -4096, 4096), clamp(w.y, -2048, 384)
        if not self.rand() & 0x3F:
            w.c = 15 - (self.rand() & 0x1F)
        if p.z + 512 < w.z:
            w.c = -(self.rand() & 0xF)
        if w.z < -4096:
            w.c = self.rand() & 0xF

    def shoot(self, side: int) -> None:
        ship = self.wing if side else self.player
        shots, missiles = self.shots[side], self.missiles[side]
        if ship.aux == 1:
            if not any(s.on for s in shots):
                shots[0].set(176, ship.x, ship.y + 32, ship.z)
                shots[1].x, shots[1].y, shots[1].z = ship.x, s16(ship.y + 32), ship.z
        else:
            index, s = free(shots)
            if s:
                x = ship.x + ((index & 1) << 7) - 64
                if ship.aux == 0:
                    s.set(152, x, ship.y - (side << 6) + 64, ship.z, vz=-512)
                else:
                    s.set(148, x, ship.y - (side << 7) + 128, ship.z, vz=-512)
        if ship.d not in (0, 1):
            return
        index, m = free(missiles)
        if not m:
            return
        if ship.d == 0:
            m.set(145, ship.x, ship.y + 64, ship.z + 64, vz=-256)
            m.sel = self.find_target(m.z) & 0xFF
        else:
            odd = index & 1
            vy = self.cos(ship.rz)
            m.set(146, ship.x, ship.y - odd * 96 + 64, ship.z,
                  cdiv(self.sin(ship.rz), 256), cdiv(-vy if odd else vy, 256), -64)
            m.sel = 0

    def find_target(self, z: int) -> int:
        start = self.frame % 48
        for d in range(49):
            slot = (start + d) % 48 + 16
            e = self.actors[slot]
            if e.on & 0x80 and e.flags & 1 and self.actors[d].kind != 14 and e.z < z:
                return slot
        return -1

    def step_missiles(self, side: int) -> None:
        ship = self.wing if side else self.player
        for m in self.missiles[side]:
            m.t = (m.t + 1) & 0xFF
            if m.t == 255 or m.z < -32000 or ship.z + 1024 < m.z:
                m.flags = 0
            if not m.on:
                continue
            if m.flags & 1 and m.t >= 17:
                if not self.frame & 3 and m.sel < len(self.actors):
                    e = self.actors[m.sel]
                    if e.z < m.z and e.on & 0x80 and e.flags & 1:
                        nx, ny, _, _ = self.normalize(e.x - m.x, e.y - m.y, 0)
                        m.vx = min(64, cdiv(m.vx + cdiv(nx, 64), 2))
                        m.vy = cdiv(m.vy + cdiv(ny, 64), 2)
                        if m.vy >= 65:
                            m.vx = 64
            elif m.t >= 17 and m.sel == 0:
                m.sel, m.t, m.vz = 1, 0, -512
                m.vx, m.vy = cdiv(m.vx, 16), cdiv(m.vy, 16)
            m.move()

    def step_shots(self, side: int) -> None:
        ship = self.wing if side else self.player
        shots = self.shots[side]
        for s in shots:
            s.t = (s.t + 1) & 0xFF
            if s.t == 255 or s.z < -32000:
                s.flags = 0
            if s.on and s.flags & 0x2F in (4, 8):
                s.move()
        beam = shots[0]
        if beam.flags & 0xA0 == 160:
            beam.t = (beam.t + 1) & 0xFF
            if beam.t >= 3:
                for s, dx in ((shots[0], 64), (shots[1], -64)):
                    s.x, s.y, s.z = s16(ship.x + dx), s16(ship.y + 32), ship.z
            if beam.t >= 129:
                shots[0].flags = shots[1].flags = 0

    # Bombs

    def bomb_slot(self) -> str | None:
        return next((n for n in ("c", "b", "a") if getattr(self.player, n) in (3, 4)), None)

    def bomb_check(self, flags: int) -> int:
        p = self.player
        if any(b.on for b in self.bombs):
            return -1
        if self.burst:
            return 1
        if p.mode & 0x80 or not flags & 0x40:
            return 0
        slot = self.bomb_slot()
        if slot is None:
            return 0
        kind = getattr(p, slot)
        p.mode |= 0xC0
        self.clear_weapons()
        clear(self.bullets)
        if kind == 3:
            self.burst = 1
        else:
            self.bombs[0].set(144, p.x, p.y, p.z - 200, vz=-8)
        return kind

    def bomb(self, flags: int) -> None:
        if not self.bomb_check(flags):
            return
        p, w = self.player, self.wing
        state = self.bomb_check(flags)
        if state == 1:
            if not self.frame & 3 and self.burst_t >= 65:
                self.blast(None)
        elif state == -1:
            t = self.bombs[0].t
            if not t & 3:
                if t >= 129:
                    self.blast(self.bombs[0])
                if t >> 2 < 16:
                    self.bombs[t >> 2].set(144, p.x, p.y + 16, p.z - 100, vz=-32)
                w.x += cdiv(p.x - w.x, 2)
                w.y += cdiv(p.y - w.y, 2)
                w.z += cdiv(p.z - w.z - 512, 2)
        if self.burst:
            if self.burst_t < 260:
                self.burst_t += 1
                return
            self.burst = self.burst_t = 0
            p.mode &= 0x3F
            self.blast(None)
        else:
            for b in self.bombs:
                if b.t >= 255:
                    b.flags = 0
                    break
                if b.t >= 128:
                    b.vz = -1024
                if b.z < -32000:
                    b.flags = 0
                if b.on:
                    b.t += 1
                    b.move()
            else:
                return
            p.mode &= 0x3F
            clear(self.bombs)
            self.blast(self.bombs[0])
        slot = self.bomb_slot()
        if slot:
            setattr(p, slot, 0)

    def blast(self, centre: Shot | None) -> None:
        for e in self.actors[16:64]:
            if not e.live:
                continue
            if centre is None:
                hit = 2
            else:
                hit = (max(0, 4096 - abs(centre.x - e.x)) + max(0, 4096 - abs(centre.y - e.y))) // 256
            e.hp = max(0, e.hp - hit)
            if not e.hp:
                self.add_score(self.scores[e.kind % 17])

    # Collisions

    def hurt(self, ship: Actor, amount: int) -> None:
        ship.mode |= 4
        ship.hp = max(0, ship.hp - amount)
        ship.t = 16

    def collide(self) -> None:
        for ship in (self.player, self.wing):
            if ship.mode & 0x80:
                continue
            for b in self.bullets:
                if b.on and abs(b.z - ship.z) < 256 and abs(b.y - ship.y) < 128 and abs(b.x - ship.x) < 128:
                    b.flags = 0
                    self.hurt(ship, 4)
                    break
        for ship, group in ((self.player, self.enemies), (self.wing, self.actors[:16])):
            if ship.mode & 0x80:
                continue
            for e in group:
                if e.on & 0xC0 and e.hp and abs(e.z - ship.z) < 256:
                    reach = e.r << 4
                    if abs(e.y - ship.y) < reach and abs(e.x - ship.x) < reach:
                        self.hurt(ship, 12)
                        break
        mode = self.mode
        if (mode == 12 and self.round) or (mode == 22 and self.round >= 2) or (mode == 32 and self.round >= 3):
            return
        flat = BOSS_SCORE.get(mode)
        targets = [e for e in self.enemies if e.live]
        for side, ship in ((0, self.player), (1, self.wing)):
            for shots in (self.shots[side], self.missiles[side]):
                self.hit(shots, ship, targets, flat)
        self.score = min(SCORE_MAX, self.score // 10 * 10 + 1)

    def hit(self, shots: list[Shot], ship: Actor, targets: list[Actor], flat: int | None) -> None:
        if shots[0].flags & 0x20 and self.frame & 1:
            for s in shots[:2]:
                for e in targets:
                    reach = e.r * 16 + 24
                    if e.live and e.z < ship.z and abs(s.x - e.x) < reach and abs(s.y - e.y) < reach:
                        value = flat or self.scores[e.kind % 17]
                        e.hp -= 1
                        self.score += value // 20 + (0 if e.hp else value)
        for s in shots:
            kind = s.flags & 0xF
            if not s.on or not kind:
                continue
            hit = self.damage[kind]
            pad = 96 if kind == 8 else 48
            for e in targets:
                reach = e.r * 16
                if abs(s.z - e.z) >= reach + 256 or not e.live:
                    continue
                if abs(s.x - e.x) < reach + pad and abs(s.y - e.y) < reach + pad:
                    value = flat or self.scores[e.kind % 17]
                    e.hp = max(0, e.hp - hit)
                    s.t = s.flags = 0
                    self.score += value // 10 * hit
                    if not e.hp:
                        e.flags &= 0xF0
                        self.score += value
                    break

    def fire_at(self, pos: tuple, speed: int, flags: int) -> None:
        _, b = free(self.bullets)
        if not b:
            return
        speed = speed or 256
        x, y, z = (s16(v) for v in pos)
        b.set(0x80, x, y, z, vz=speed)
        b.sel = flags & 0xFF
        if flags & 0x80:
            p = self.player
            dx, dy, dz = p.x - x, p.y - y, p.z - z
            if flags & 0x40:
                dx += 127 - (self.rand() & 0xFF)
                dy += 127 - (self.rand() & 0xFF)
                dz += 127 - (self.rand() & 0xFF)
            nx, ny, nz, _ = self.normalize(dx, dy, dz)
            k = 4096 // speed + 1
            b.vx, b.vy, b.vz = cdiv(nx, k), cdiv(ny, k), cdiv(nz, k)

    # Items

    def drop(self, e: Actor, kind: int) -> None:
        _, item = free(self.items)
        if item:
            vx = 63 - (self.rand() & 0x7F)
            vy = 63 - (self.rand() & 0x7F)
            item.set(0x80, e.x, e.y, e.z, vx, vy, 80)
            item.sel = kind

    @staticmethod
    def near(item: Shot, ship: Actor) -> bool:
        return abs(item.z - ship.z) < 512 and abs(item.y - ship.y) < 512 and abs(item.x - ship.x) < 512

    def collect(self) -> None:
        p, w = self.player, self.wing
        weapon, toggle = None, False
        for item in self.items:
            if not item.on or not self.near(item, p):
                continue
            self.score += 1000
            item.flags = 0
            kind = item.sel
            if kind in (0, 1):
                weapon = kind
            elif kind == 2:
                toggle = True
            elif kind in (3, 4):
                slot = "a" if not p.a else "b" if not p.b else "c"
                setattr(p, slot, kind)
            elif kind == 5:
                p.hp = min(255, p.hp + 16)
            elif kind == 6:
                self.bonus_t = 32
                self.bonus = BONUSES[self.rand() & 7]
                self.score += self.bonus
            elif kind == 7:
                weapon = -1
            self.score = min(SCORE_MAX, self.score)
        for item in self.items:
            if not item.on or item.sel in (3, 4) or not self.near(item, w):
                continue
            item.flags = 0
            if item.sel in (0, 1, 7):
                w.aux = item.sel
            elif item.sel == 2:
                w.d = 0 if w.d in (-1, 1) else 1
            elif item.sel == 5:
                w.hp = min(255, w.hp + 16)
        if weapon is not None and weapon != p.aux:
            p.aux = weapon
            for s in self.shots[0]:
                s.flags &= ~0x20
        if toggle:
            p.d = 0 if p.d in (-1, 1) else 1

    def step_items(self) -> None:
        for item in self.items:
            item.t = (item.t + 1) & 0xFF
            if item.t == 255:
                item.t = 0
                item.flags = (item.flags + 1) & 0xFF
            if item.flags == 133 or item.z >= 10001:
                item.flags = 0
            if not item.on:
                continue
            item.move()
            item.vx -= (item.vx > 0) - (item.vx < 0)
            item.vy -= (item.vy > 0) - (item.vy < 0)
            if not item.flags & 4:
                item.x, item.y = clamp(item.x, -2048, 2048), clamp(item.y, -1792, 128)
                if (self.player.z + 16 < item.z and item.vz > 0) or (item.z < -4096 and item.vz < 0):
                    item.vz = -item.vz

    # Boss rigs

    def rig(self, mode: int) -> None:
        spec = BOSSES[mode]
        ov = self.ov
        self.boss = spec
        self.pose = self.poses[spec["file"]]
        self.keys = self.key_table(spec["keys"], spec["modes"], spec["nodes"])
        self.rest = self.key_table(REST_KEYS, REST_MODES, 30) if mode == 12 else self.keys
        n = spec["parts"]
        self.part_nodes = ov.table("B", spec["kind"], n)
        self.part_radius = ov.table("B", spec["radius"], n * spec["stride"])
        self.part_hp = ov.table("B", spec["hp"], n * 2)
        self.part_offset = ov.table("h", spec["offset"], n * 2 * spec["stride"])
        self.parts = self.actors[16:16 + n]
        self.node = [[0, 0, 0] for _ in range(64)]
        self.angle = [[0, 0, 0] for _ in range(64)]
        self.face = (0, 0)
        self.matrices: dict[tuple, list] = {}
        self.frames: dict[tuple, tuple] = {}

    def key_table(self, keys: int, modes: int, count: int) -> list[tuple]:
        return [(self.ov.u32(keys + i * 8), self.ov.u8(modes + i * 2)) for i in range(count)]

    def pose_nodes(self, nodes, frame: int, table=None) -> None:
        table = table or self.keys
        for i in nodes:
            address, fixed = table[i - 1]
            key = (address, 0 if fixed else frame)
            pos = self.frames.get(key)
            if pos is None:
                pos = self.frames[key] = tuple(self.pose.table("h", address + key[1] * 6, 3))
            self.node[i] = list(pos)

    def key(self, address: int, index: int) -> tuple:
        k = (address, -1 - index)
        found = self.frames.get(k)
        if found is None:
            found = self.frames[k] = tuple(self.pose.table("h", address + index * 12, 6))
        return found

    def ptr(self, table: int, index: int = 0) -> int:
        return self.ov.u32(table + index * 4)

    def move(self, i: int, dx=0, dy=0, dz=0, rx=0, ry=0, rz=0, fx=0, fy=0) -> None:
        n, a = self.node[i], self.angle[i]
        n[0] += dx
        n[1] += dy
        n[2] += dz
        if fx and fy:
            n[0] += cdiv(self.player.x - n[0], fx)
            n[1] += cdiv(self.player.y - n[1], fy)
        a[0], a[1], a[2] = s16(a[0] + rx), s16(a[1] + ry), s16(a[2] + rz)

    def ease(self, i: int, address: int, index: int, fx: int = 0, fy: int = 0) -> None:
        x, y, z, rx, rz, ry = self.key(address, index)
        self.move(i, x, y, z, rx, ry, rz, fx, fy)

    def set_angle(self, i: int, address: int) -> None:
        _, _, _, rx, rz, ry = self.key(address, 0)
        self.angle[i] = [rx, ry, rz]

    def matrix(self, i: int = 0) -> list:
        key = tuple(self.angle[i])
        m = self.matrices.get(key)
        if m is not None:
            return m
        m = [[4096, 0, 0], [0, 4096, 0], [0, 0, 4096]]
        for degrees, r0, r1, flip in ((key[0], 1, 2, 1), (key[2], 0, 1, 1), (key[1], 0, 2, -1)):
            turn = cdiv(degrees << 12, 360)
            index = (abs(turn) & 0xFFF) * 2
            s, c = self.rot[index] * flip, self.rot[index + 1]
            if turn < 0:
                s = -s
            top, low = m[r0], m[r1]
            m[r0] = [s16((c * u - s * v) >> 12) for u, v in zip(top, low)]
            m[r1] = [s16((s * u + c * v) >> 12) for u, v in zip(top, low)]
        if len(self.matrices) > 4096:
            self.matrices.clear()
        self.matrices[key] = m
        return m

    def world(self, i: int) -> tuple:
        x, y, z = (s16(v) for v in self.node[i])
        root = self.node[0]
        return tuple(root[r] + s16((row[0] * x + row[1] * y + row[2] * z) >> 12)
                     for r, row in enumerate(self.matrix()))

    def node_shot(self, i: int, dx: int, dy: int, dz: int, speed: int, flags: int) -> None:
        x, y, z = self.world(i)
        self.fire_at((x + dx, y + dy, z + dz), speed, flags)

    def spread_shot(self, i, mx, ox, my, oy, dz, speed, flags) -> None:
        dx = (self.rand() & mx) + ox
        dy = (self.rand() & my) + oy
        self.node_shot(i, dx, dy, dz, speed, flags)

    def clear_parts(self) -> None:
        for e in self.enemies:
            e.reset()

    def make_parts(self) -> None:
        stride = self.boss["stride"]
        for i, (e, n) in enumerate(zip(self.parts, self.part_nodes)):
            e.reset()
            e.on = 0x80
            e.x, e.y, e.z = (s16(v) for v in self.node[n])
            e.rx, e.ry, e.rz = self.angle[n]
            e.hp, e.t, e.d = self.part_hp[i * 2], self.part_hp[i * 2 + 1], 1
            e.r = self.part_radius[i * stride]
            e.flags = 1

    def place(self, i: int, dx: int, dy: int) -> bool:
        e = self.parts[i]
        x, y, z = self.world(self.part_nodes[i])
        e.x, e.y, e.z = s16(x + dx), s16(y + dy), s16(z)
        if e.hp < 21 and e.d < e.t:
            e.hp = self.part_hp[i * 2]
            e.d += 1
            return True
        return False

    def place_all(self) -> None:
        for i, e in enumerate(self.parts):
            e.r = self.part_radius[i]
            if self.place(i, self.part_offset[i * 2], self.part_offset[i * 2 + 1]) and self.mode == 22:
                self.actors[17].kind = 1

    def percent(self) -> int:
        left = sum(e.hp for e in self.parts)
        total = sum(self.part_hp[i * 2] * e.t for i, e in enumerate(self.parts))
        return 100 - left * 100 // total

    def pulse(self, e: Actor) -> None:
        now = self.percent()
        if e.mode < now:
            if e.state >= 3:
                e.mode, e.state = now, 0
            else:
                e.state += 1

    def ram(self, slots, radius: int | None) -> None:
        for slot in slots:
            e = self.actors[slot]
            e.on, e.z = 64, 2048
            if radius is not None:
                e.r = radius

    def unram(self, slots) -> None:
        for slot in slots:
            self.actors[slot].on = 0x80

    def drift(self, e: Actor, wait: int) -> None:
        if wait < e.state:
            found = pick(DRIFT, e.mode)
            if found:
                self.move(0, found[0], found[1], fx=200, fy=200)
            e.mode += 1
            e.state = 0
        if e.mode >= 124:
            e.mode = e.state = 0
        else:
            e.state = (e.state + 1) & 0xFF

    # Boss 1

    def boss_one(self) -> None:
        p = self.player
        if self.sub == 0:
            self.rig(12)
            self.move(0, p.x - 3000, p.y + 1000, -68000, ry=190)
            self.pose_nodes(range(1, 31), 0)
            self.reset_one(False)
            self.advance()
        elif self.sub == 1:
            if self.count < 1150:
                self.intro(self.count)
            else:
                self.reset_one(True)
                self.advance()
            self.count += 1
        elif self.sub == 2:
            self.face_parts()
            self.pulse(self.actors[20])
            self.roster()
            if self.percent() >= 80:
                self.round += 1
                self.advance()
            self.count += 1
        else:
            if self.count == 240:
                self.enter(21)
            else:
                self.count += 1

    def reset_one(self, parts: bool) -> None:
        self.clear_parts()
        if parts:
            self.make_parts()
        self.actors[17].mode = 1

    def intro(self, t: int) -> None:
        a = self.actors
        if t == 199:
            self.ease(0, INTRO_KEYS, 1, 40, 40)
            self.angle[0] = [0, 0, 0]
        elif t == 500:
            self.pose_nodes(range(1, 31), 1, self.rest)
            a[20].kind = 1
            self.arm_angles(13, 0)
            self.arm_angles(9, 3)
        elif 515 <= t < 555:
            self.ease(0, INTRO_KEYS, 14, 10, 10)
            if a[20].kind:
                self.intro_arm(a[19], 13, 0)
                self.intro_arm(a[18], 9, 3)
        elif t == 649:
            self.pose_nodes(range(1, 31), 1, self.rest)
            a[17].mode = a[17].kind = 1
        elif 650 <= t < 810:
            self.ease(0, INTRO_KEYS, 16, 20, 200)
            if a[17].kind == 1:
                self.transform(1)
        elif 810 <= t < 950:
            self.ease(0, INTRO_KEYS, 16, 20, 100)
            self.spread_shot(27, 0x3FF, -512, 0x3FF, -512, 2000, 400, 129)
        elif t == 950:
            self.ease(0, INTRO_KEYS, 16, 20, 100)
            self.pose_nodes(range(1, 31), 29, self.rest)
            a[17].kind = 2
        elif 951 <= t < 1150:
            self.ease(0, INTRO_KEYS, 16, 20, 100)
            if a[17].kind == 2:
                self.transform(-1)
        else:
            found = pick(INTRO, t)
            if found:
                self.ease(0, INTRO_KEYS, *found)

    def arm_angles(self, node: int, base: int) -> None:
        for i in range(3):
            self.set_angle(node + i, self.ptr(STEP_KEYS, base + i))

    def intro_arm(self, e: Actor, node: int, base: int) -> None:
        if e.state > 3:
            self.arm_pose(node, base, e.mode)
            e.mode += 1
            e.state = 0
        if e.mode >= 8:
            self.actors[20].kind = e.mode = e.state = 0
            self.pose_nodes(range(node, node + 3), 1, self.rest)
        else:
            e.state += 1

    def arm_step(self, e: Actor, node: int, base: int) -> None:
        wait = 0 if 12 <= e.mode < 22 else 1
        if e.state > wait:
            self.arm_pose(node, base, e.mode)
            e.mode += 1
            e.state = 0
        if e.mode >= 50:
            e.mode = e.state = 0
            self.actors[18 if node == 9 else 19].kind = 0
            self.pose_nodes(range(node, node + 3), 1, self.rest)
        else:
            e.state += 1

    def arm_pose(self, node: int, base: int, step: int) -> None:
        found = pick(STEP_POSE, step)
        if found:
            for i in range(3):
                self.ease(node + i, self.ptr(STEP_KEYS, base + i), found[0])
        slots = (18, 19, 20, 21, 23, 24, 25)
        if 20 <= step < 30:
            self.ram(slots[:1], None)
            self.ram(slots[1:], 20)
        elif step == 30:
            self.unram(slots)

    def transform(self, way: int) -> None:
        e = self.actors[17]
        if e.state > 2:
            self.pose_nodes(range(1, 31), e.mode, self.rest)
            e.mode = (e.mode + way) & 0xFF
            e.state = 0
        if (way > 0 and e.mode >= 30) or (way < 0 and e.mode == 0):
            e.kind = e.state = 0
            e.mode = 29 if way > 0 else 1
        else:
            e.state += 1

    def face_parts(self) -> None:
        a = self.actors
        form = a[17].mode
        for i, (e, n) in enumerate(zip(self.parts, self.part_nodes)):
            if form == 1:
                self.face = (self.part_offset[i * 4], self.part_offset[i * 4 + 1])
                e.r = self.part_radius[i * 2]
                if (n == 28 and a[16].kind == 1) or (n in (21, 27, 28) and a[21].kind == 1):
                    e.r = self.part_radius[i * 2 + 1]
            elif form == 29:
                self.face = (self.part_offset[i * 4 + 2], self.part_offset[i * 4 + 3])
                e.r = self.part_radius[i * 2 + 1]
                if n in (27, 28) and a[22].kind and not a[23].kind:
                    e.r = 0
            self.place(i, *self.face)

    def roster(self) -> None:
        a = self.actors
        self.action()
        e = a[17]
        if a[16].kind in (0, 2, 3, 4) and e.mode == 1 and self.count >= 601:
            e.kind = 1
        if e.kind == 1:
            self.transform(1)
        if e.kind == 2:
            self.transform(-1)

    def action(self) -> None:
        a = self.actors
        e = a[16]
        kind, step, t = e.kind, e.mode, e.state
        if kind > 8:
            return
        if kind in (0, 4):
            if t >= 3:
                sign = 1 if kind == 0 else -1
                for end, dx, dy, dz in SWEEP:
                    if step < end:
                        self.move(0, sign * dx, dy, dz, fx=50, fy=50)
                        break
                e.mode, e.state = step + 1, 0
                if not e.mode & 1:
                    for dx in (500, -500):
                        self.node_shot(27, dx, (self.rand() & 0xFF) - 128, 2000, 300, 0)
            done = e.mode >= 60 or self.rand() % 200 == 0
        elif kind == 2:
            if t >= 3:
                dz = cdiv(-16800 - self.node[0][2], 15)
                self.move(0, -100 if 5 <= step < 15 else 100, 0, dz, fx=50, fy=50)
                e.mode, e.state = step + 1, 0
                if not e.mode & 1:
                    if a[17].mode == 1:
                        self.spread_shot(21, 0x1FF, 244, 0x1FF, -256, 2000, 250, 130)
                        self.spread_shot(21, 0x1FF, -756, 0x1FF, -256, 2000, 250, 130)
                    elif self.percent() < 50:
                        self.spread_shot(21, 0x1FF, 44, 0x1FF, 744, 2000, 250, 130)
                        self.spread_shot(21, 0x1FF, -556, 0x1FF, 744, 2000, 250, 130)
                    else:
                        self.spread_shot(27, 0x3FF, -512, 0x3FF, -512, 2000, 400, 129)
            done = e.mode >= 20
        else:
            run, wait, fast, fast_wait, limit = {
                1: (self.act_arms, 2, (25, 125), 0, 150),
                3: (self.act_charge, 3, (20, 50), 1, 80),
                5: (self.act_dash, 3, (40, 70), 0, 121),
                6: (self.act_cannon, 3, (0, 0), 0, 80),
                7: (self.act_volley, 3, (0, 0), 0, 50),
                8: (self.act_cut, 3, (0, 0), 0, 115),
            }[kind]
            if t >= (fast_wait if fast[0] <= step < fast[1] else wait):
                run(step)
                e.mode, e.state = step + 1, 0
                if kind == 7:
                    self.spread_shot(27, 0x3FF, -312, 0x1FF, -512, 2000, 250, 64)
                    self.spread_shot(27, 0x3FF, -712, 0x1FF, -512, 2000, 250, 64)
            done = e.mode >= limit or (kind != 3 and a[17].kind == 1)
        if done:
            e.mode = e.state = 0
            self.next_action()
        else:
            e.state += 1

    def next_action(self) -> None:
        a = self.actors
        m = self.rand() % 100
        form = a[17].mode
        if form == 1:
            if m < 20:
                kind = 0
            elif m < 40:
                kind = 4
            elif m < 55:
                kind = 1 if a[21].hp or a[25].hp else 7
            elif m < 70:
                kind = 2
            elif m < 90:
                kind = 3
            else:
                kind = 7
            a[16].kind = kind
        elif form == 29:
            a[16].kind = 2 if m < 40 else 5 if m < 70 else 6 if m < 95 else 8

    def act_arms(self, s: int) -> None:
        a = self.actors
        if s < 15:
            self.move(0, 0, -30, -30, rx=-1, fx=50, fy=50)
        elif 16 <= s < 25:
            self.move(0, 0, -30, -30, fx=50, fy=50)
        elif s == 25:
            for e, node, base in ((a[18], 9, 3), (a[19], 13, 0)):
                if not e.kind:
                    e.kind = 1
                    self.arm_angles(node, base)
        elif 26 <= s < 125:
            for e, node, base in ((a[18], 9, 3), (a[19], 13, 0)):
                if e.kind and a[17].mode == 1:
                    self.arm_step(e, node, base)
        elif 125 <= s < 135:
            self.move(0, 0, 30, 30, fx=50, fy=50)
        elif 135 <= s < 150:
            self.move(0, 0, 30, 30, rx=1, fx=50, fy=50)

    def act_charge(self, s: int) -> None:
        if s < 20:
            self.move(0, dz=-300, fx=50, fy=50)
        elif s < 47:
            self.move(0, dz=800, fx=20, fy=30)
        elif 50 <= s < 80:
            self.move(0, dz=-520, fx=50, fy=50)
        if 45 <= s < 55:
            self.ram(range(17, 27), 20)
        if s == 55:
            self.unram(range(16, 27))

    def group(self, table: int, nodes, index: int | None) -> None:
        for k, n in enumerate(nodes):
            if index is None:
                self.set_angle(n, self.ptr(table, k))
            else:
                self.ease(n, self.ptr(table, k), index)

    def act_dash(self, s: int) -> None:
        a = self.actors
        if s < 19:
            self.move(0, dz=-400, fx=50, fy=50)
        if s == 19:
            a[22].kind = 1
            self.group(LINE_KEYS, LINE_NODES, None)
        if 40 <= s < 67:
            self.move(0, dz=800, fx=20, fy=30)
        if 70 <= s < 100:
            self.move(0, dz=-480, fx=50, fy=50)
        if s == 100:
            a[23].kind = 1
            a[22].mode = a[22].state = 0
        if (20 <= s < 39 or 101 <= s < 121) and a[22].kind:
            e = a[22]
            if e.mode < 10 and e.state:
                self.group(LINE_KEYS, LINE_NODES, 2 if a[23].kind else 1)
                e.mode, e.state = e.mode + 1, 0
            if e.mode >= 10:
                if a[23].kind:
                    a[23].kind = e.kind = e.mode = e.state = 0
                    self.pose_nodes(range(1, 31), 29, self.rest)
            else:
                e.state += 1
        if 66 <= s < 72:
            self.ram((16,), 10)
            self.ram((17, 18), 30)
        elif s == 72:
            self.unram((16, 17, 18))

    def sequence(self, e: Actor, fast: range, wait: int, limit: int, run, form: int, nodes) -> None:
        if e.state >= (wait if e.mode in fast else 1):
            run(e.mode)
            e.mode, e.state = e.mode + 1, 0
        if e.mode >= limit:
            e.kind = e.mode = e.state = 0
            self.pose_nodes(nodes, form, self.rest)
        else:
            e.state += 1

    def act_cannon(self, s: int) -> None:
        e = self.actors[24]
        if s < 14:
            self.move(0, 0, -20, -30, fx=50, fy=500)
        elif s == 14:
            e.kind = 1
            self.group(STAGE_KEYS, STAGE_NODES, None)
        elif s < 65:
            if e.kind == 1:
                self.sequence(e, range(16, 18), 1, 42, self.cannon_pose, 29, range(1, 31))
            self.move(0, fx=50, fy=500)
        if 65 <= s < 80:
            self.move(0, 0, 15, 30, fx=50, fy=500)

    def cannon_pose(self, s: int) -> None:
        found = pick(((0, 10, 1), (16, 18, 2), (18, 28, 3)), s)
        if found:
            self.group(STAGE_KEYS, STAGE_NODES, found[0])
        elif 32 <= s < 42:
            self.group(STAGE_KEYS, STAGE_NODES[:4], 4)
        if 16 <= s < 28:
            self.node_shot(18, 0, 0, 5000, 800, 132)

    def act_volley(self, s: int) -> None:
        a = self.actors
        if s == 1:
            a[21].kind = 1
            self.group(STEP_KEYS + 24, (1, 2, 3), None)
        elif 2 <= s < 50 and a[21].kind == 1:
            e = a[21]
            if e.state:
                if e.mode < 8:
                    self.group(STEP_KEYS + 24, (1, 2, 3), 1)
                elif 28 <= e.mode < 36:
                    self.group(STEP_KEYS + 24, (1, 2, 3), 2)
                e.mode, e.state = e.mode + 1, 0
            if e.mode >= 36:
                e.kind = e.mode = e.state = 0
                self.pose_nodes(range(1, 4), 1, self.rest)
            else:
                e.state += 1

    def act_cut(self, s: int) -> None:
        e = self.actors[25]
        if s < 14:
            self.move(0, 0, -20, -30, rx=-1, fx=50, fy=500)
        elif s == 14:
            e.kind = 1
            self.group(CUT_KEYS, CUT_NODES, None)
        elif s < 100:
            if e.kind == 1:
                self.sequence(e, range(30, 40), 0, 74, self.cut_pose, 29, range(1, 31))
            self.move(0, fx=50, fy=500)
        if 100 <= s < 114:
            self.move(0, 0, 15, 30, rx=1, fx=50, fy=500)

    def cut_pose(self, s: int) -> None:
        def at(k: int, index: int) -> None:
            self.ease(CUT_NODES[k], self.ptr(CUT_KEYS, k), index)

        if s < 10:
            self.group(CUT_KEYS, CUT_NODES, 1)
        elif 14 <= s < 24:
            self.group(CUT_KEYS, CUT_NODES[:11], 2)
        elif 30 <= s < 40 or 44 <= s < 54:
            index = 3 if s < 40 else 4
            at(6, index)
            at(10, index)
        elif 54 <= s < 74:
            index = 3 if s < 64 else 4
            for k in range(11):
                at(k, index + 2 if k in (6, 10) else index)
            if s >= 64:
                at(11, 2)
                at(12, 2)
        e = self.actors[20]
        if 40 <= s < 45:
            x, y, _ = self.world(8)
            e.on, e.x, e.y, e.z, e.r = 64, s16(x), s16(y), 2048, 40
        elif s == 45:
            e.on = 0x80

    # Boss 2

    def boss_two(self) -> None:
        p, a = self.player, self.actors
        if self.sub == 0:
            self.rig(22)
            self.move(0, p.x, p.y + 1100, -1600, rx=-10, ry=180)
            self.pose_nodes(range(1, 36), 0)
            for head in (1, 2, 3):
                self.head_reset(head)
            for i in range(4):
                self.set_angle(29 + i, self.ptr(TAIL_INIT, i + 1))
            self.set_angle(35, self.ptr(TAIL_INIT))
            self.clear_parts()
            self.make_parts()
            for slot in (18, 19, 20):
                a[slot].kind = 1
            self.advance()
            return
        if self.sub == 1:
            self.tail_guns(3)
            self.tail_anim()
            self.heads()
            self.place_all()
            if self.count % 240 == 0:
                self.rand()
            if self.count < 300:
                self.move(0, 0, -2, -40, fx=60, fy=60)
            else:
                self.advance()
        elif self.sub == 2:
            self.place_all()
            self.pulse(a[22])
            if not a[16].kind:
                self.tail_guns(5)
            self.tail_anim()
            self.drift(a[23], self.heads())
            if not (a[16].hp or a[17].hp or a[18].hp):
                self.spread_shot(28, 0x1FF, -256, 0x1FF, -256, 1000, 400, 196)
            if self.count % 240 == 0:
                self.rand()
            if self.percent() >= 85 and not a[16].hp and not a[17].hp:
                self.round += 1
                self.advance()
        else:
            self.move(0, 3, 5, -20)
            if self.count == 440:
                self.enter(31)
                return
        self.count += 1

    def tail_guns(self, wait: int) -> None:
        a = self.actors
        e = a[16]
        if wait < e.state:
            self.pose_nodes(range(22, 28), e.mode)
            e.mode, e.state = e.mode + 1, 0
            if e.mode % 3 == 0:
                for n in (22, 23):
                    self.spread_shot(n, 0x1FF, -256, 0x1FF, -256, 1000, 200, 196)
        if e.mode >= 30:
            e.mode = e.state = 0
            self.pose_nodes(range(22, 28), 0)
            if a[17].kind == 1:
                e.kind = 1
        else:
            e.state += 1

    def tail_anim(self) -> None:
        e = self.actors[17]
        if e.state > 6:
            self.ease(35, self.ptr(TAIL_KEYS), 2 if 5 <= e.mode < 15 else 1)
            e.mode, e.state = e.mode + 1, 0
        if e.mode >= 20:
            e.mode = e.state = 0
            self.pose_nodes((35,), 0)
            self.set_angle(35, self.ptr(TAIL_KEYS))
        else:
            e.state += 1
        e = self.actors[21]
        if e.state > 4:
            s = e.mode
            index = next((k for end, k in TAIL_POSE if s < end), 0)
            if index:
                self.group(TAIL_KEYS + 4, range(29, 33), index)
            else:
                index = 7 if s < 54 else 8 if s < 62 else 9
                self.group(TAIL_KEYS + 4, range(29, 32), index)
                if index > 7:
                    self.ease(32, self.ptr(TAIL_KEYS, 4), index - 1)
            e.mode, e.state = s + 1, 0
        if e.mode >= 70:
            e.mode = e.state = 0
            for i in range(4):
                self.pose_nodes((29 + i,), 0)
                self.set_angle(29 + i, self.ptr(TAIL_KEYS, i + 1))
        else:
            e.state += 1

    def head_pose(self, head: int, index: int | None) -> None:
        base = (head - 1) * 7
        for k in range(7):
            n, address = head + k * 3, self.ptr(HEAD_KEYS, base + k)
            if index is None:
                self.pose_nodes((n,), 0)
                self.set_angle(n, address)
            else:
                self.ease(n, address, index)

    def head_reset(self, head: int) -> None:
        self.head_pose(head, None)

    def head_next(self, head: int) -> None:
        m = self.rand() % 100
        e = self.actors[17 + head]
        e.kind = 0 if self.actors[17].kind else 1 if m < 50 else 2 if m < 70 else 3

    def head_done(self, head: int, e: Actor, limit: int) -> None:
        if e.mode >= limit:
            e.mode = e.state = 0
            self.head_next(head)
            self.head_reset(head)
        else:
            e.state += 1

    def heads(self) -> int:
        a = self.actors
        last = 4
        for head in (1, 2, 3):
            e, part = a[17 + head], a[15 + head]
            kind = e.kind
            if kind == 1 or (kind == 2 and head == 1):
                wait = {1: 4 if kind == 1 else 2, 2: 3, 3: 2}[head]
                if wait < e.state:
                    self.head_pose(head, 1 if e.mode < 20 else 2)
                    e.mode, e.state = e.mode + 1, 0
                if 30 <= e.mode < 33 and part.hp:
                    self.node_shot(head, 0, 100, 1000, 200, 131)
                self.head_done(head, e, 40)
            elif kind == 2:
                if (4 if head == 2 else 3) < e.state:
                    self.head_pose(head, 14 if e.mode < 10 else 15)
                    e.mode, e.state = e.mode + 1, 0
                    if part.hp and not e.mode & 1:
                        self.spread_shot(head, 0x1FF, -256, 0x1FF, 244, 1000, 400, 130)
                self.head_done(head, e, 20)
            elif kind == 3:
                s = e.mode
                if e.state >= (1 if 30 <= s < 35 else 3):
                    found = pick(((0, 8, 3), (8, 16, 4), (16, 26, 5), (30, 35, 6), (35, 45, 7)), s)
                    if found:
                        self.head_pose(head, found[0])
                        if found[0] == 6 and part.hp:
                            self.node_shot(head, 0, 100, 1000, 200, 131)
                    e.mode, e.state = s + 1, 0
                self.head_done(head, e, 45)
            else:
                continue
            last = head
        if a[17].kind == 1 and not (a[18].kind or a[19].kind or a[20].kind):
            e = a[18]
            if e.state > 4:
                s = e.mode
                found = pick(((0, 10, 8), (10, 20, 9), (20, 30, 10), (80, 90, 11),
                              (90, 100, 12), (100, 110, 13)), s)
                for head in (1, 2, 3):
                    if found:
                        self.head_pose(head, found[0])
                    else:
                        self.spread_shot(28, 0x3FF, -512, 0x3FF, -512, 1000, 500, 134)
                e.mode, e.state = s + 1, 0
            if e.mode == 80:
                a[16].kind = 0
            if e.mode >= 110:
                e.mode = e.state = a[17].kind = 0
                for head in (1, 2, 3):
                    self.head_next(head)
                for head in (1, 2, 3):
                    self.head_reset(head)
            else:
                e.state += 1
            last = 4
        return last

    # Boss 3

    def boss_three(self) -> None:
        p, a = self.player, self.actors
        if self.sub == 0:
            self.rig(32)
            self.move(0, p.x, p.y - 3000, -15000, rx=30, ry=180)
            self.pose_nodes(range(1, 34), 0)
            self.clear_parts()
            self.glow = 0x60
            self.advance()
            return
        if self.sub == 1:
            self.drift(a[16], 5)
            self.body(7)
            self.move(0, 0, 1, fx=50, fy=500)
            if abs(self.node[0][1] - p.y) < 100:
                self.make_parts()
                self.advance()
            self.guns()
        elif self.sub == 2:
            self.place_all()
            self.pulse(a[21])
            self.arms()
            self.guns()
            if self.percent() >= 85 and not (a[16].hp or a[19].hp or a[20].hp):
                self.round += 1
                self.advance()
        elif self.sub == 3:
            self.place_all()
            t = self.count
            if t < 100:
                self.body(1)
                self.drift(a[16], 5)
            elif t < 500:
                self.drift(a[16], 5)
                self.body((t - 60) // 40)
            elif t >= 550:
                if self.glow < 255:
                    self.glow += 1
                else:
                    self.advance()
        else:
            self.parts[1].r = self.part_radius[1]
            self.place(1, self.part_offset[2], self.part_offset[3])
            if self.count == 1:
                for i in range(33):
                    a[27 + i].x = self.rand() % 8 + 5
            for i in range(33):
                self.node[i + 1][1] += a[27 + i].x
            if self.count >= 600:
                self.round += 1
                self.go(45)
                return
        self.count += 1

    def body(self, wait: int) -> None:
        a = self.actors
        e = a[17]
        if wait < e.state:
            if a[18].kind == 1 or a[19].kind in (1, 2):
                self.pose_nodes(range(13, 26), e.mode)
                self.pose_nodes(range(28, 34), e.mode)
            else:
                self.pose_nodes(range(1, 34), e.mode)
            e.mode, e.state = e.mode + 1, 0
        if e.mode >= 48:
            e.mode = e.state = 0
        else:
            e.state += 1

    def guns(self) -> None:
        a = self.actors
        t = a[16].mode
        if a[16].hp:
            if t % 5 == 0:
                self.node_shot(25, 0, 0, 1000, 150, 197)
        elif a[17].hp:
            if t % 5 == 1:
                self.node_shot(25, 0, -700, 1000, 300, 196)
        elif a[18].hp:
            if t & 3 == 1:
                self.node_shot(25, 0, -1500, 1000, 400, 132)
        elif t % 3 == 1:
            self.spread_shot(25, 0x1FF, -256, 0x1FF, -256, 1000, 400, 132)
        if (not a[19].hp or not a[20].hp) and not t & 1:
            for slot, n in ((21, 13), (24, 19), (22, 15), (25, 21), (23, 17), (26, 23)):
                if a[slot].hp:
                    self.node_shot(n, 0, 0, 1000, 400, 129)

    def tentacle(self, side: int, count: int, index: int | None, first: int = 0) -> None:
        for k in range(first, count):
            n = (26 if side == 0 else 27) if k == 6 else (1 if side == 0 else 7) + k
            address = self.ptr(ARM_KEYS, side * 7 + k)
            if index is None:
                self.set_angle(n, address)
            else:
                self.ease(n, address, index)

    def arms(self) -> None:
        a = self.actors
        self.drift(a[16], 5)
        level = a[20]
        now = self.percent()
        if now != level.mode:
            level.mode = now
            level.kind = 1
        if level.mode >= 100:
            self.advance()
        else:
            m = level.mode
            self.body(6 if m < 32 else 5 if m < 48 else 4 if m < 64 else 3 if m < 72 else 2)
            if level.kind:
                self.rand()
                level.kind = 0
        left, right = a[18], a[19]
        if level.mode < 75 and not left.kind and a[19].hp and self.rand() % 200 == 0:
            left.kind = 1
            self.pose_nodes((*range(1, 7), 26), 0)
            self.tentacle(0, 7, None)
        if level.mode < 75 and not right.kind and a[20].hp:
            roll = self.rand() % 200
            if roll < 2:
                right.kind = roll + 1
                self.pose_nodes((*range(7, 13), 27), 0)
                self.tentacle(1, 7, None)
        if left.kind:
            s = left.mode
            self.arm_run(left, 2 if 28 <= s < 30 else 4, 77, self.left_pose, range(1, 7))
        if right.kind == 1:
            s = right.mode
            wait = 1 if 28 <= s < 38 else 3 if 38 <= s < 52 else 4
            self.arm_run(right, wait, 90, self.right_pose, range(7, 13))
        if right.kind == 2:
            self.arm_run(right, 5, 100, self.right_pose2, range(7, 13))

    def arm_run(self, e: Actor, wait: int, limit: int, run, nodes) -> None:
        if e.state >= wait:
            run(e.mode)
            e.mode, e.state = e.mode + 1, 0
        if e.mode >= limit:
            e.kind = e.mode = e.state = 0
            self.pose_nodes((*nodes, 27), 0)
        else:
            e.state += 1

    def left_pose(self, s: int) -> None:
        volleys = {27: (400, 400, 400), 34: (400, 300, 500), 41: (400, 400, 300)}
        if s < 10:
            self.tentacle(0, 7, 1)
        elif 14 <= s < 24:
            self.tentacle(0, 4, 2)
        elif s in volleys:
            for speed in volleys[s]:
                self.spread_shot(5, 0x7F, -64, 0x3F, -32, 1000, speed, 193)
        elif 28 <= s < 49:
            quick = (s - 28) % 7 < 2
            self.tentacle(0, 4, 3 if quick else 4)
            self.tentacle(0, 7, 2 if quick else 3, 4)
        elif 53 <= s < 63:
            self.tentacle(0, 4, 5)
            self.tentacle(0, 7, 4, 5)
        elif 67 <= s < 77:
            self.tentacle(0, 4, 6)
            self.tentacle(0, 5, 4, 4)
            self.tentacle(0, 7, 5, 5)

    def right_pose(self, s: int) -> None:
        found = pick(((0, 10, 7, 1), (14, 24, 4, 2), (28, 38, 5, 3), (42, 52, 5, 4),
                      (56, 66, 4, 5), (70, 80, 7, 6)), s)
        if found:
            self.tentacle(1, *found)
        if 36 <= s < 44:
            self.ram((20,), 30)
        elif s == 44:
            self.unram((20,))

    def right_pose2(self, s: int) -> None:
        found = pick(((0, 10, 1), (14, 24, 2), (80, 90, 5), (90, 100, 6)), s)
        if found:
            self.tentacle(1, 7, found[0])
        if 50 <= s < 70:
            self.node_shot(11, 0, 0, 1000, 500, 134)

    # Results

    def make_tally(self) -> None:
        p = self.player
        base = self.score + self.round * 1000000
        time = 0
        if self.round >= 3:
            shield = 500000 if p.hp == 255 else p.hp * 1000
            time = self.time * 300
        else:
            shield = p.hp * 100
        bomb = 500000 if p.c else 250000 if p.b else 100000 if p.a else 0
        self.tally = [base, time, bomb, shield, min(SCORE_MAX, base + time + bomb + shield)]
        self.go(8)
        self.roll = 0
        for address in TALLY:
            self.note(address)

    def reveal(self) -> None:
        row, rolling = divmod(self.phase_mode, 2)
        if row < 5:
            goal = self.tally[row]
            if not rolling:
                self.roll = 0
                self.phase_mode += 1
            else:
                if self.roll < goal and not self.frame & 1:
                    for k in range(7):
                        if self.roll < goal % (10 ** (k + 1)):
                            self.roll += 10 ** k
                            break
                self.roll = min(self.roll, goal)
                if self.roll == goal:
                    self.phase_mode += 1
        if self.trig & festival.PAD_CIRCLE:
            if self.phase_mode < 10:
                self.phase_mode = 10
                return
            self.score = self.tally[4]
            if self.ranks[2][0] < self.score:
                self.rank_row = next(i for i, (score, _) in enumerate(self.ranks) if score < self.score)
                self.ranks.insert(self.rank_row, [self.score, list(self.ov.text(BLANK_NAME))])
                del self.ranks[3]
                self.name_col = self.wheel_no = self.wheel_ofs = self.wheel_spd = 0
                self.go(9)
            else:
                self.go(5)
            self.note(RANK_TITLE)

    def name_entry(self) -> None:
        pad = self.pad
        if pad & festival.PAD_RIGHT and self.wheel_spd < 0:
            self.wheel_spd = 1
        if pad & festival.PAD_LEFT and self.wheel_spd > 0:
            self.wheel_spd = -1
        self.wheel_ofs -= self.wheel_spd * 5
        if self.wheel_ofs == 0:
            if not pad & 0xA000:
                self.wheel_spd = 0
            if pad & festival.PAD_RIGHT:
                self.wheel_spd += 1
            if pad & festival.PAD_LEFT:
                self.wheel_spd -= 1
            self.wheel_spd = clamp(self.wheel_spd, -2, 2)
        if self.wheel_ofs > 50:
            self.wheel_no, self.wheel_ofs = self.wheel_no + 1, -50
        if self.wheel_ofs < -50:
            self.wheel_no, self.wheel_ofs = self.wheel_no - 1, 50
        self.wheel_no %= 40
        name = self.ranks[self.rank_row][1]
        if self.trig & festival.PAD_CROSS:
            if self.name_col:
                self.name_col -= 1
                name[self.name_col] = self.ov.text(NAME_ERASE)
            return
        if self.trig & festival.PAD_CIRCLE:
            if self.wheel_no == 39:
                self.finish_name()
                return
            if self.name_col != 3:
                name[self.name_col] = self.wheel[self.wheel_no]
                self.name_col += 1
        if self.trig & PAD_START:
            self.finish_name()

    def finish_name(self) -> None:
        name = self.ranks[self.rank_row][1]
        del name[self.name_col:]
        self.go(5)

    # Host

    def autopilot(self) -> int:
        """Headless pilot: line up with targets, dodge incoming fire, and tap shoot."""
        mode = self.mode
        tap = self.frame % 8 == 0
        if mode == 9:
            if self.name_col < 3:
                return festival.PAD_CIRCLE if tap else 0
            return PAD_START if tap else 0
        if mode not in BANNERS:
            return festival.PAD_CIRCLE if tap else 0
        p = self.player
        auto, roll, shot, bomb = self.options
        pad = 0
        targets = [e for e in self.enemies if e.live and e.z < p.z]
        goal = None
        if targets:
            if mode in BOSSES:
                goal = min(targets, key=lambda e: (e.hp + (e.t - e.d) * 255) + abs(e.x - p.x) // 8)
            else:
                goal = min(targets, key=lambda e: abs(e.x - p.x) + abs(e.y - p.y) - e.z // 8)
        tx, ty = (goal.x, goal.y - 96) if goal else (0, -700)
        for item in self.items:
            if item.on and item.sel in (2, 3, 4, 5) and abs(item.z - p.z) < 1500:
                tx, ty = item.x, item.y
                break
        threat = None
        for b in self.bullets:
            if b.on and 0 < p.z - b.z < 3000:
                ahead = (p.z - b.z) // max(1, b.vz)
                bx, by = b.x + b.vx * ahead, b.y + b.vy * ahead
                if abs(bx - p.x) < 220 and abs(by - p.y) < 220:
                    threat = (bx, by)
                    break
        if threat is None:
            for e in self.enemies:
                if e.on & 0xC0 and e.hp and e.r and -200 < p.z - e.z < 2500:
                    reach = e.r * 16 + 120
                    if abs(e.x - p.x) < reach and abs(e.y - p.y) < reach:
                        threat = (e.x, e.y)
                        break
        if threat:
            tx = p.x + (600 if p.x >= threat[0] else -600)
            ty = p.y + (400 if p.y >= threat[1] else -400)
            if abs(tx) > 3000:
                tx = -tx
            if not -1900 < ty < 300:
                ty = -800
            if self.frame % 4 == 0 and not p.state:
                pad |= ROLL_BUTTONS[roll][0 if tx > p.x else 1]
        tx, ty = clamp(tx, -3500, 3500), clamp(ty, -1950, 300)
        if tx > p.x + 24:
            pad |= festival.PAD_LEFT
        elif tx < p.x - 24:
            pad |= festival.PAD_RIGHT
        if ty > p.y + 24:
            pad |= festival.PAD_DOWN
        elif ty < p.y - 24:
            pad |= festival.PAD_UP
        if auto or self.frame % max(2, self.ctx.mash_every // 4) == 0:
            pad |= SHOT_BUTTONS[shot]
        if self.frame % 600 == 300 and (p.hp < 120 or (mode in BOSSES and self.sub == 2)):
            pad |= BOMB_BUTTONS[bomb]
        return pad

    def clock_text(self) -> str:
        t = max(0, self.time)
        return f"{t // 3600}:{(t % 3600) // 60:02d}.{(t % 60) * 60 // 100:02d}"

    def status(self) -> str:
        if not self.played:
            return "TACO"
        p = self.player
        bombs = sum(1 for v in (p.a, p.b, p.c) if v)
        score = self.score + self.round * 1000000 if self.mode in BANNERS or self.mode == 45 else self.tally[0]
        text = (f"{self.text(HUD_SCORE)} {score}  "
                f"{self.text(HUD_TIME)} {self.clock_text()}  shield {p.hp}  bombs {bombs}")
        if self.mode in BOSSES and self.boss and self.sub == 2:
            text += f"  boss {self.percent()}%"
        if self.bonus_t:
            text += f"  +{self.bonus}"
        return text

    def captions(self) -> list[tuple]:
        if self.finished:
            return []
        mode, out = self.mode, []
        white, gold = "#ffffff", "#ffd040"
        if mode == 3:
            if not self.sub or self.count & 4:
                out.append((160, 192, self.text(MENU[self.cursor]), gold))
        elif mode == 4:
            out.append((160, 56, self.text(OPTION_TITLE), white))
            for i, row in enumerate(OPTION_ROWS):
                label = self.text(row)
                if i < 4:
                    value = self.text(OPTION_VALUES[i][self.options[i]])
                    label += "  " + BUTTON_NAMES.get(value, value)
                out.append((160, 104 + i * 24, label, gold if i == self.option_row else white))
        elif mode == 5:
            out.append((160, 60, self.text(RANK_TITLE), gold))
            for i, (score, name) in enumerate(self.ranks):
                out.append((160, 110 + i * 24, f"{self.text(RANK_ROWS[i])}  {score}  {''.join(name)}", white))
        elif mode == 7:
            out.append((160, 120, self.controls + " X returns to the menu.", white))
        elif mode in BANNERS:
            if self.clock < 96 and self.frame & 0x10:
                out.append((160, 120, self.text(BANNERS[mode]), gold))
        elif mode == 45:
            if self.frame & 0x10:
                out.append((160, 120, self.ending, gold))
        elif mode == 8:
            row, rolling = divmod(self.phase_mode, 2)
            for i, address in enumerate(TALLY):
                if i > row:
                    break
                value = self.tally[i] if i < row else self.roll if rolling else ""
                out.append((160, 48 + i * 36, f"{self.text(address)}  {value}", gold if i == 4 else white))
        elif mode == 9:
            out.append((160, 50, "".join(self.ranks[self.rank_row][1]), gold))
            for k in range(-3, 4):
                no = (self.wheel_no + k) % 40
                char = "END" if no == 39 else self.wheel[no]
                out.append((160 - k * 32, 120, char, gold if not k else white))
            out.append((160, 180, "Left and Right turn the wheel. C picks, X erases, Enter finishes.", white))
        return out

    def project(self, x: int, y: int, z: int, size: float):
        p = self.player
        depth = p.z - z
        if depth < 256:
            return None
        scale = 1280 / depth
        dx, dy = (p.x - x) * scale, (y - p.y) * scale
        if p.rz:
            c, s = self.cos(p.rz) / 4096, self.sin(p.rz) / 4096
            dx, dy = dx * c - dy * s, dx * s + dy * c
        return 160 + dx, 120 + dy, clamp(size * scale, 1, 40)

    def sprites(self) -> list[tuple]:
        if self.mode not in BANNERS or self.finished:
            return []
        out = []

        def add(x, y, z, size, colour):
            spot = self.project(x, y, z, size)
            if spot and -40 < spot[0] < 360 and -40 < spot[1] < 280:
                out.append((z, (*spot, colour)))

        if self.boss and self.mode in BOSSES:
            for i in range(1, self.boss["nodes"] + 1):
                add(*self.world(i), 120, "#3a3050")
        for e in self.enemies:
            if not e.on & 0xC0:
                continue
            colour = "#ffb040" if e.mode == 255 or not e.hp else "#e05050" if e.r else "#806060"
            add(e.x, e.y, e.z, max(e.r, 3) * 16, colour)
        for item in self.items:
            if item.on:
                add(item.x, item.y, item.z, 96, "#40e080")
        for shots, colour in ((self.shots[0], "#80e0ff"), (self.shots[1], "#4080c0"),
                              (self.missiles[0], "#ffb040"), (self.missiles[1], "#c08040"),
                              (self.bombs, "#ff60ff"), (self.bullets, "#ffffff")):
            for s in shots:
                if s.on:
                    if s.flags & 0x20:
                        for beam in shots[:2]:
                            for dz in range(1024, 16000, 1024):
                                add(beam.x, beam.y, beam.z - dz, 48, colour)
                        continue
                    add(s.x, s.y, s.z, 48, colour)
        w = self.wing
        add(w.x, w.y, w.z, 64, "#60a0ff")
        out.sort(key=lambda item: item[0])
        p = self.player
        aim = "#ff4040" if p.mode & 4 else "#40ff80" if p.mode & 0x80 else "#c0c8d8"
        return [spot for _, spot in out] + [(160, 120, 3, aim)]

    def result(self) -> dict:
        return self.ctx.result(
            ending=self.ending or "exit",
            bosses=min(self.round, 3),
            score=self.tally[4] if self.played else 0,
            shield=self.player.hp if self.played else 0,
            time=self.clock_text(),
            ranking=", ".join(f"{''.join(n)} {s}" for s, n in self.ranks),
        )


def play(ctx: festival.Context) -> dict:
    return festival.run(ctx, Taco(ctx))
