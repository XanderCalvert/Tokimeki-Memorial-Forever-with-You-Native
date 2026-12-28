"""Ball rolling (oodama korogashi) from Rev 4 `TAIIKU.EXN`.

Confirmed on the local Rev 4 dump. The player and one partner push the
same ball up the screen. Three rival teams run at fixed speeds and may
stumble. The first screen of the event picks the partner from girls 0 to
10 whose flag bit 1 is set. Frame order inside the race is the one at
`0x80139714`: timers, player push, ball force, ball position, player
walk, partner, course, speed, rivals.

| Step | Overlay |
|---|---|
| Player push | `0x8013CFFC` |
| Ball force and position | `0x8013D250`, `0x8013D3DC` |
| Player walk and recovery | `0x8013A9C4` |
| Partner AI, one routine per girl | `0x8013B3CC` |
| Partner recovery | `0x8013CC40` |
| Course | `0x8013E080` |
| Speed | `0x8013DA50` |
| Rivals and placings | `0x8013FF24`, `0x8014010C` |
| Results and rewards | `0x801398D8` |

`x` is the screen axis at sprite `+0x26` and `y` the one at `+0x2A`.
Host RNG stands in for BIOS `rand`. The start line waits on a CD voice in
the original; PC starts at once.
"""
from __future__ import annotations

import random
import struct

import taiiku
from taiiku import (
    PAD_ACTION,
    PAD_DOWN,
    PAD_LEFT,
    PAD_RIGHT,
    PAD_UP,
    high_half,
)

import disc
import exe

EXE_PATH = "PSX.EXE"
RSIN_ADDR = 0x800DD590
SPEEDS_ADDR = 0x8014A280
PARTNER_COUNT = 11
SOLO_PARTNER = 2
GOAL = 0xE00
START_FRAMES = 4
BANNER_START = 0xA0
BANNER_END = -0x1C0
STUMBLE_ZONES = ((0x400, 0x600), (0xA00, 0xC00))
STUMBLE_FRAMES = 0xF1
FREE = 0xFF
RESULT_WAITS = {3: 91, 4: 181, 5: 241}
VOICE_A, VOICE_B, VOICE_C = 0x800, 0x801, 0x802

WALK = {
    PAD_UP: (0, -0x20000),
    PAD_DOWN: (0, 0x20000),
    PAD_LEFT: (-0x24000, 0),
    PAD_RIGHT: (0x24000, 0),
    PAD_UP | PAD_RIGHT: (0x22000, -0x1E000),
    PAD_DOWN | PAD_RIGHT: (0x22000, 0x1E000),
    PAD_UP | PAD_LEFT: (-0x22000, -0x1E000),
    PAD_DOWN | PAD_LEFT: (-0x22000, 0x1E000),
}


def vmax_for(sports: int, condition: int = 0, partner: int = 0) -> int:
    sports = taiiku.fit_sports(sports, condition)
    cuts = (400, 300, 200, 100) if partner == SOLO_PARTNER else (160, 100, 75, 50)
    for cut, cap in zip(cuts, (0x18000, 0x16000, 0x14000, 0x12000)):
        if sports >= cut:
            return cap
    return 0x10000


def load_rsin_table(image: disc.DiscImage) -> list[int]:
    ram = exe.load_exe(EXE_PATH, image.read_file(EXE_PATH)).ram
    offset = RSIN_ADDR - 0x80000000
    return [struct.unpack_from("<h", ram, offset + index * 2)[0] for index in range(1025)]


def rsin_raw(table: list[int], angle: int) -> int:
    angle &= 0xFFF
    if angle < 0x401:
        return table[angle]
    if angle < 0x801:
        return table[0x800 - angle]
    if angle < 0xC01:
        return -table[angle - 0x800]
    return -table[0x1000 - angle]


def rsin(table: list[int], angle: int) -> int:
    if angle < 0:
        return -rsin_raw(table, (-angle) & 0xFFF)
    return rsin_raw(table, angle)


def rcos(table: list[int], angle: int) -> int:
    if angle < 0:
        angle = -angle
    angle &= 0xFFF
    if angle < 0x401:
        return table[0x400 - angle]
    if angle < 0x801:
        return -table[angle - 0x400]
    if angle < 0xC01:
        return table[angle - 0x800]
    return -table[0xC00 - angle]


def with_high_half(fix: int, half: int) -> int:
    """Signed 16.16 write of the high half, so comparisons keep their sign."""
    return (half << 16) | (fix & 0xFFFF)


def trunc_div(value: int, by: int) -> int:
    return -(-value // by) if value < 0 else value // by


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def side_of(x: int, y: int, ball_x: int, ball_y: int) -> int:
    """Where the player stands around the ball. 1 is behind it, the push spot."""
    reach = ball_y + 16
    if reach <= y <= 48 and ball_x - 80 <= x <= ball_x + 80:
        return 1
    if ball_x + 80 < x:
        return 2 if y < reach else 6
    if x < ball_x - 80:
        return 3 if y < reach else 5
    return 0


class TamaRace:
    def __init__(
        self,
        overlay: bytes,
        table: list[int],
        sports: int = taiiku.NEW_GAME_SPORTS,
        condition: int = 0,
        partner: int = 0,
        girls: list[dict] | None = None,
        seed: int = 1,
    ) -> None:
        self.girls = girls if girls is not None else taiiku.new_game_girls()
        if not 0 <= partner < PARTNER_COUNT:
            raise taiiku.TaiikuError(f"ball-rolling partner must be 0 to 10: {partner}")
        if not self.girls[partner].get("eligible"):
            raise taiiku.TaiikuError(f"girl {partner} is not available as a partner yet")
        self.table = table
        self.rng = random.Random(seed)
        self.sports = sports
        self.partner = partner
        self.vmax = vmax_for(sports, condition, partner)
        self.rival_speed = taiiku.read_words(overlay, SPEEDS_ADDR, 3)
        self.frames = 0
        self.phase = "start"
        self.start_step = 0
        self.finished = False
        self.course = 0
        self.dist = 0
        self.speed = 0
        self.mash_timer = 0
        self.force_timer = 0
        self.speed_timer = 0
        self.hits = 0
        self.falls = 0
        self.voice = None
        self.rivals = [0, 0, 0]
        self.stumble = [0, 0, 0]
        self.stumble_timer = [0, 0, 0]
        self.ranks = [FREE] * 4
        self.place = None
        self.results_step = 0
        self.zoom = 0x1200
        self.fade = taiiku.ExeFade()
        self.rewards = None
        self._reset_team()
        self.partner_xf = -32 << 16
        self.target = [-32, 48]

    def _reset_team(self) -> None:
        """`0x8013AF84`: put both walkers and the ball back on the course."""
        self.rail = 0
        self.player_step = 0
        self.partner_step = 0
        self.banner = BANNER_START
        self.lat = self.fwd = 0
        self.partner_lat = self.partner_fwd = 0
        self.lat_in = self.fwd_in = 0
        self.lat_force = self.fwd_force = 0
        self.ball_lat = 0
        self.ball_fwd = 0x80 << 16
        self.ball_x4 = 0
        self.ball_y2 = 0x100
        self.side = 1
        self.xf, self.yf = 32 << 16, 48 << 16
        self.partner_xf, self.partner_yf = self._partner_home() << 16, 48 << 16
        self.clock = 0
        self.half = 0
        self.line = 0
        self.distracted = False

    def _partner_home(self) -> int:
        return -32 if self.course % 3 == 0 or self.partner == SOLO_PARTNER else 0

    # Positions are 16.16. The dump writes only the high half when it clamps.
    @property
    def x(self) -> int:
        return high_half(self.xf)

    @x.setter
    def x(self, value: int) -> None:
        self.xf = with_high_half(self.xf, value)

    @property
    def y(self) -> int:
        return high_half(self.yf)

    @y.setter
    def y(self, value: int) -> None:
        self.yf = with_high_half(self.yf, value)

    @property
    def px(self) -> int:
        return high_half(self.partner_xf)

    @px.setter
    def px(self, value: int) -> None:
        self.partner_xf = with_high_half(self.partner_xf, value)

    @property
    def py(self) -> int:
        return high_half(self.partner_yf)

    @py.setter
    def py(self, value: int) -> None:
        self.partner_yf = with_high_half(self.partner_yf, value)

    @property
    def ball_x(self) -> int:
        return self.ball_x4 >> 3

    @property
    def ball_y(self) -> int:
        return self.ball_y2 >> 3

    @property
    def travelled(self) -> int:
        """Pixels covered on the rivals' 3584-pixel scale."""
        start = (0, 512, 768, 0, 512, 768, 0)
        base = (0, 1024, 1280, 1536, 2560, 2816, 3072)
        return base[self.course] + high_half(self.dist) - start[self.course]

    def _push_vector(self, from_x: int, power: int, lean: int) -> tuple[int, int]:
        angle = -(((self.ball_x - from_x) << 10) >> 6)
        if self.course % 3:
            angle -= lean
        sine = rsin(self.table, angle)
        cosine = rcos(self.table, angle)
        return -trunc_div(power * sine, 4096), trunc_div(power * cosine, 4096)

    def close_enough(self) -> bool:
        across = abs(self.ball_x - self.x)
        along = abs(self.ball_y - self.y)
        return self.side == 1 and along - 16 <= 16 - (across >> 2)

    def _player_push(self, trig: int) -> None:
        if self.rail:
            self.lat_in = self.fwd_in = 0
            return
        if self.close_enough() and trig & PAD_ACTION:
            self.hits += 1
            self.fwd_force = max(self.fwd_force, 0)
            self.lat, self.fwd = self._push_vector(self.x, 0x10000, 0x200)
            self.mash_timer = 0
        elif self.mash_timer >= 11:
            self.mash_timer = 0
            if self.partner_fwd > 0 or self.distracted:
                self.lat = self.fwd = 0
            else:
                self.fwd -= 0x4000
                if self.lat_force > 0:
                    self.lat -= 0x4000
                elif self.lat_force < 0:
                    self.lat += 0x4000
        self.lat_in = self.lat + self.partner_lat
        self.fwd_in = self.fwd + self.partner_fwd

    def _ball_force(self) -> None:
        if self.rail and self.player_step == 4 and self.partner_step == 4:
            self.fwd_force = 0
            self.lat_force = -0x10000 if self.rail == 1 else 0x10000
            return
        if self.force_timer < 11:
            return
        self.force_timer = 0
        self.fwd_force = clamp(self.fwd_force + self.fwd_in, 0, 0x10000)
        mixed = self.lat_force + self.lat_in
        if (self.lat_force > 0 and mixed <= 0) or (self.lat_force < 0 and mixed >= 0):
            self.lat = self.partner_lat = self.lat_in = mixed = 0
        self.lat_force = clamp(mixed, -0x10000, 0x10000)

    def _ball_move(self) -> None:
        self.ball_fwd += 0x18000 if self.fwd_in <= 0 else -0x10000
        self.ball_lat += self.lat_force
        across = high_half(self.ball_lat)
        if across > 96 or across < -96:
            self.rail = 1 if across > 0 else 2
            self.ball_lat = with_high_half(self.ball_lat, 96 if across > 0 else -96)
            self.falls += 1
            self.lat_force = 0
            self.distracted = False
            self.player_step = self.partner_step = 0
        self.ball_fwd = with_high_half(self.ball_fwd, clamp(high_half(self.ball_fwd), 0, 128))
        self.ball_x4 = high_half(self.ball_lat << 2)
        self.ball_y2 = high_half(self.ball_fwd << 1)

    def _player_walk(self, held: int) -> None:
        if self.side == 7:
            self._player_recover()
        else:
            dx, dy = WALK.get(held & 0xF000, (0, 0))
            self.xf += dx
            self.yf += dy
            self.x = clamp(self.x, -160, 144)
            self.y = clamp(self.y, -24, 48)
            left, right, reach = self.ball_x - 80, self.ball_x + 80, self.ball_y + 16
            if self.side in (0, 1):
                # Side 0 follows the EXE cursor in the dump. The clamps here keep it unreachable.
                self.y = max(self.y, reach)
            elif self.side == 2 and self.x <= right:
                self.x = right + 1
            elif self.side == 3 and self.x >= left:
                self.x = left - 1
            elif self.side == 5 and self.x >= left and self.y < reach:
                self.x, self.y = left - 1, reach
            elif self.side == 6 and self.x <= right and self.y < reach:
                self.x, self.y = right + 1, reach
        self.side = 7 if self.rail else side_of(self.x, self.y, self.ball_x, self.ball_y)

    def _player_recover(self) -> None:
        sign = 1 if self.rail == 1 else -1
        if self.player_step == 0:
            if self.y < self.ball_y + 16 and abs(self.x - self.ball_x) < 80:
                self.y = self.ball_y + 16
            self.banner -= 8
            if self.banner < BANNER_END and self.speed == 0:
                self.player_step = 1
        elif self.player_step in (1, 2):
            self.player_step += 1
        elif self.player_step == 3:
            self.x, self.y = 144 * sign, 16
            self.player_step = 4
        elif self.player_step == 4:
            if self.partner_step != 4:
                return
            self.x, self.y = self.ball_x + 96 * sign, self.ball_y - 16
            if self.ball_lat * sign <= 0:
                self.lat_force = 0
                self.player_step = 5
                if self.rail == 2:
                    self.x = -80
        elif self.player_step == 5:
            if self.y < 48:
                self.y += 2
            else:
                self.y = 48
                self.player_step = 6
        elif self.player_step == 6:
            if (self.x - 32) * sign > 0:
                self.x -= 2 * sign
            else:
                self.x = 32
                self.player_step = 7
        elif self.partner_step >= 7:
            self._reset_team()

    def _partner_recover(self) -> None:
        sign = 1 if self.rail == 1 else -1
        if self.partner_step == 0:
            if self.py < self.ball_y + 16 and abs(self.px - self.ball_x) < 80:
                self.py = self.ball_y + 16
            if self.banner < BANNER_END and self.speed == 0:
                self.partner_step = 1
        elif self.partner_step in (1, 2):
            self.partner_step += 1
        elif self.partner_step == 3:
            self.px, self.py = 144 * sign, 32
            self.partner_step = 4
        elif self.partner_step == 4:
            if self.player_step < 4:
                return
            self.px, self.py = self.ball_x + 96 * sign, self.ball_y
            if self.ball_lat * sign <= 0:
                self.lat_force = 0
                self.partner_step = 5
                if self.rail == 2:
                    self.px = -80
        elif self.partner_step == 5:
            if self.py < 48:
                self.py += 2
            else:
                self.py = 48
                self.partner_step = 6
        elif self.partner_step == 6:
            home = self._partner_home()
            if (self.px - home) * sign > 0:
                self.px -= 2 * sign
            else:
                self.px = home
                self.partner_step = 7

    # Partner helpers: `0x8013C890`, `0x8013C95C`, `0x8013C7AC`.
    def _partner_go(self, step: int) -> None:
        for axis, name in enumerate(("partner_xf", "partner_yf")):
            here = high_half(getattr(self, name))
            if self.target[axis] + 2 < here:
                setattr(self, name, getattr(self, name) - step)
            elif here + 2 < self.target[axis]:
                setattr(self, name, getattr(self, name) + step)

    def _partner_block(self) -> None:
        reach = self.ball_y + 16
        if self.py < reach and self.ball_x - 80 < self.px < self.ball_x + 80:
            self.py = reach
        if self.py < reach and self.ball_x - 80 < self.px < self.ball_x:
            self.px = self.ball_x - 80
        if self.py < reach and self.ball_x < self.px < self.ball_x + 80:
            self.px = self.ball_x + 80

    def _partner_push(self, power: int) -> None:
        if abs(self.ball_x - self.px) >= 80:
            self.partner_lat = self.partner_fwd = 0
            return
        self.fwd_force = max(self.fwd_force, 0)
        self.partner_lat, self.partner_fwd = self._push_vector(self.px, power, 0x100)

    def _partner_step_to(self, step: int) -> None:
        self._partner_go(step)
        self._partner_block()

    def _aim(self, lead: int = 0, spread: int = 0, corner: bool = False) -> None:
        """Set the walk target behind the ball, leading its drift or its offset."""
        aim = high_half((self.ball_x << 16) + self.lat_force * lead)
        aim += trunc_div(self.ball_x * spread, 48)
        if corner and self.course % 3 and (self.ball_x4 >= 0 or self.lat_force > 0):
            aim = self.ball_x + 32
        self.target = [aim, self.ball_y + 16]

    def _speak(self, voice: int) -> None:
        self.voice = voice

    def _alternate(self) -> None:
        self._speak(VOICE_B if self.line else VOICE_A)
        self.line = 0 if self.line else 1
        self.clock += 1

    def _chat(self, every: int, first: int = 1) -> None:
        """Two alternating lines on a timer. Line state 2 is a complaint that clears."""
        if self.clock == 0 or self.clock % every or self.clock < first:
            return
        if self.line == 2:
            self.line = 0
        else:
            self._alternate()

    def _partner_think(self) -> None:
        getattr(self, f"_girl_{self.partner}")()

    def _girl_0(self) -> None:
        self._partner_step_to(0x18000)
        if not self.clock & 4:
            self._partner_push(0x10000)
        if self.clock % 6 == 0:
            self._aim(lead=40, spread=40, corner=True)
        if self.clock >= 570:
            self._speak(VOICE_C)
            self.line = self.clock = 0
        self._chat(30)

    def _girl_1(self) -> None:
        if self.clock == 600:
            self._speak(VOICE_C)
            self.distracted = True
            self.partner_lat = self.partner_fwd = self.line = 0
        elif self.clock >= 721:
            self.distracted = False
            self.clock = 0
        elif self.clock >= 601:
            if self.py < 48:
                self.py += 1
        else:
            self._partner_step_to(0x10000)
            if not self.clock & 8:
                self._partner_push(0x8000)
            if not self.clock & 0xF:
                self._aim(spread=80, corner=True)
        if not self.distracted:
            self._chat(45)

    def _girl_2(self) -> None:
        # She never pushes. The speed table asks for more sports instead.
        if self.clock == 1:
            self._speak(VOICE_A)
        elif self.clock >= 721:
            self.clock = 0

    def _girl_3(self) -> None:
        if self.clock >= 600:
            self._speak(VOICE_C)
            self.line = self.clock = 0
        self._partner_step_to(0x10000)
        if not self.clock & 8:
            self._partner_push(0x9000)
        if not self.clock & 0xF:
            self._aim(spread=80, corner=True)
        self._chat(45)

    def _girl_4(self) -> None:
        if self.clock >= 560:
            self._speak(VOICE_C)
            self.line = self.clock = 0
        self._partner_step_to(0x15000)
        if not self.clock & 4:
            self._partner_push(0xF000)
        if not self.clock & 0xC:
            if self.clock >= 551:
                if self.px + 30 < self.x:
                    self.target[0] = self.x - 30
                elif self.x < self.px - 30:
                    self.target[0] = self.x + 30
                self.target[1] = self.y
            else:
                self._aim(lead=80)
        self._chat(35)

    def _girl_5(self) -> None:
        if self.clock == 1:
            gap = self.ball_x - self.px
            if (gap > 32 and self.lat_force > 0) or (gap < -32 and self.lat_force < 0):
                self._speak(VOICE_C)
                self.line = 2
        if self.clock >= 136:
            self.clock = 0
        self._partner_step_to(0x12000)
        if not self.clock & 0x1F:
            self._partner_push(0xC000)
        if not self.clock & 0xF:
            self._aim(spread=79)
        if self.line == 2 and self.clock >= 121:
            self.line = 0
        if self.clock and self.clock % 90 == 0 and self.line != 2:
            self._alternate()

    def _complain_when_stopped(self) -> None:
        if self.fwd_force == 0 and self.line != 2:
            self._speak(VOICE_C)
            self.line = 2
            self.clock = 0

    def _girl_6(self) -> None:
        self._complain_when_stopped()
        if self.clock >= 601:
            self.clock = 31
        self._partner_step_to(0x1C000)
        if not self.clock & 4:
            self._partner_push(0x12000)
        if not self.clock & 0xF:
            self._aim(lead=80)
        self._chat(30, 60)

    def _girl_7(self) -> None:
        if self.clock == 300:
            self.distracted = True
            self._alternate()
            self.partner_lat = self.partner_fwd = 0
            self._partner_block()
        elif self.clock >= 421:
            self._partner_block()
            self.distracted = False
            self.clock = 0
        elif self.clock > 300:
            self._partner_block()
        else:
            self._partner_step_to(0x12000)
            if not self.clock & 8:
                self._partner_push(0xE000)
            if not self.clock & 0xF:
                self._aim(spread=79, corner=True)

    def _girl_8(self) -> None:
        self._partner_step_to(0x15000)
        if not self.clock & 4:
            self._partner_push(0xF000)
        if not self.clock & 0xC:
            self._aim(lead=80)
        if self.line and self.clock >= 65:
            self.line = 0
        if not self.rail and not self.clock & 0x1F and not self.line:
            behind = self.ball_x - self.px
            if self.lat_force and behind * (1 if self.lat_force > 0 else -1) > 24:
                self._speak(VOICE_C)
                self.line = 1
                self.clock = 0
            elif self.lat_force:
                self._speak(VOICE_B if self.lat_force > 0 else VOICE_A)
            self.clock += 1
        if self.clock >= 129:
            self.clock = 64

    def _girl_9(self) -> None:
        self._partner_step_to(0x11800)
        if not self.clock & 8:
            self._partner_push(0x8000)
        if not self.clock & 0xF:
            self._aim(lead=80)
        if abs(self.y - self.py) < 12:
            if self.px - 32 < self.x < self.px:
                self.partner_xf += 0x11800
            elif self.px < self.x < self.px + 32:
                self.partner_xf -= 0x11800
        if self.clock >= 129:
            self.clock = 32
        self._chat(32, 33)

    def _girl_10(self) -> None:
        self._complain_when_stopped()
        if self.clock >= 601:
            self.clock = 0
        self._partner_step_to(0x18800)
        if not self.clock & 4:
            self._partner_push(0x10000)
        if not self.clock & 0xC:
            self._aim(lead=80)
        self._chat(30, 60)

    def _course_step(self) -> bool:
        """Advance the course. True when the player's ball reaches the goal."""
        here = high_half(self.dist)
        if self.course % 3 == 0:
            if self.course == 6 and here >> 1 >= 256:
                self.fwd_in = self.speed = 0
                return True
            if here >> 1 >= 512:
                self.dist = with_high_half(self.dist, here - 512)
                self.course += 1
        elif self.course % 3 == 1:
            if 2048 - here * 4 < -1023:
                self.course += 1
        elif 2048 - here * 4 < -2047:
            self.dist = 0
            self.course += 1
        return False

    def _speed_step(self) -> None:
        if self.speed_timer >= 11:
            self.speed_timer = 0
            if self.fwd_in > 0:
                self.speed += 0x2000
            else:
                self.speed -= 0x4000 if self.speed > 0x10000 else 0x1800
            if self.speed > 0xE000 and self.fwd <= 0:
                self.speed = max(self.speed - 0x4000, 0xE000)
            self.speed = clamp(self.speed, 0, self.vmax)
        self.dist += self.speed

    def _take_rank(self, runner: int) -> None:
        self.ranks[self.ranks.index(FREE)] = runner

    def _rivals_step(self) -> None:
        for lane in range(3):
            if high_half(self.rivals[lane]) < GOAL:
                if not self.stumble[lane]:
                    self.rivals[lane] += self.rival_speed[lane]
            elif self.stumble_timer[lane] != 0xFFFF:
                self.stumble_timer[lane] = 0xFFFF
                self._take_rank(lane + 1)
            here = high_half(self.rivals[lane])
            if any(low <= here < high for low, high in STUMBLE_ZONES):
                if self.rng.getrandbits(12) == 0:
                    self.stumble[lane] = 1
            if self.stumble[lane]:
                self.stumble_timer[lane] += 1
                if self.stumble_timer[lane] >= STUMBLE_FRAMES:
                    self.stumble[lane] = self.stumble_timer[lane] = 0

    def _settle_ranks(self) -> None:
        self._take_rank(0)
        self.place = self.ranks.index(0) + 1
        still = [lane for lane in range(3) if lane + 1 not in self.ranks]
        for lane in sorted(still, key=lambda lane: (-high_half(self.rivals[lane]), lane)):
            self._take_rank(lane + 1)

    def tick(self, held: int = 0, trig: int = 0) -> dict:
        if self.finished:
            return self.snapshot()
        self.frames += 1
        self.fade.clock += 1
        if self.phase == "start":
            self.start_step += 1
            if self.start_step >= START_FRAMES:
                self.phase = "race"
        elif self.phase == "race":
            self._race_step(held, trig)
        elif self.phase == "rank":
            self._settle_ranks()
            self.phase = "results"
        else:
            self._results_step()
        return self.snapshot()

    def _race_step(self, held: int, trig: int) -> None:
        self.half += 1
        if self.half >= 2:
            self.half = 0
            self.clock += 1
        self.mash_timer += 1
        self.force_timer += 1
        self.speed_timer += 1
        self._player_push(trig)
        self._ball_force()
        self._ball_move()
        self._player_walk(held)
        if self.rail:
            self._partner_recover()
        else:
            self._partner_think()
        goal = self._course_step()
        self._speed_step()
        self._rivals_step()
        if goal:
            self.phase = "rank"

    def _results_step(self) -> None:
        if self.results_step == 0:
            if self.zoom < 0x80:
                self.results_step = 1
            self.zoom -= 0x80
        elif self.results_step == 1:
            self.fade.reset()
            self.results_step = 2
        elif self.results_step == 2:
            if self.fade.fade_in():
                self.fade.reset()
                self.results_step = 3
        elif self.results_step in RESULT_WAITS:
            if self.fade.elapsed() >= RESULT_WAITS[self.results_step]:
                self.fade.reset()
                self.results_step += 1
        elif self.fade.fade_out():
            self.rewards = taiiku.apply_placing(
                self.girls, self.place, taiiku.PAIR_REWARDS, self.partner
            )
            self.finished = True

    def snapshot(self) -> dict:
        return {
            "frames": self.frames,
            "finished": self.finished,
            "phase": self.phase,
            "sports": self.sports,
            "vmax": self.vmax,
            "partner": self.partner,
            "player_x": self.x,
            "player_y": self.y,
            "partner_x": self.px,
            "partner_y": self.py,
            "ball_x": self.ball_x,
            "ball_y": self.ball_y,
            "scroll": self.travelled,
            "course": self.course,
            "rail": self.rail,
            "side": self.side,
            "hits": self.hits,
            "falls": self.falls,
            "speed": self.speed,
            "voice": self.voice,
            "rivals": [min(high_half(value), GOAL) for value in self.rivals],
            "rank": [runner for runner in self.ranks if runner != FREE],
            "place": self.place,
            "rewards": self.rewards,
            "finish_x": GOAL,
        }


def auto_pad(race: TamaRace) -> tuple[int, int]:
    """Host autopilot for headless runs. It only presses pad buttons."""
    if race.phase != "race" or race.rail:
        return 0, 0
    best, best_score = race.ball_x, None
    for x in range(race.ball_x - 40, race.ball_x + 41):
        lateral, forward = race._push_vector(x, 0x10000, 0x200)
        drift = race.lat_force + lateral + race.partner_lat
        score = forward - abs(drift) * 3 - abs(race.ball_x) * 16 - abs(x - race.ball_x)
        if forward > 0 and (best_score is None or score > best_score):
            best, best_score = x, score
    held = 0
    if race.y > race.ball_y + 18:
        held |= PAD_UP
    elif race.y < race.ball_y + 15:
        held |= PAD_DOWN
    if race.x > best + 1:
        held |= PAD_LEFT
    elif race.x < best - 1:
        held |= PAD_RIGHT
    return held, PAD_ACTION if race.close_enough() else 0


def run_tama(
    image,
    sports: int = taiiku.NEW_GAME_SPORTS,
    mash_every: int = 8,
    max_frames: int = taiiku.MAX_FRAMES,
    auto: bool = True,
    partner: int = 0,
    condition: int = 0,
    girls: list[dict] | None = None,
    seed: int = 1,
) -> dict:
    race = TamaRace(
        taiiku.load_overlay(image),
        load_rsin_table(image),
        sports,
        condition,
        partner,
        girls,
        seed,
    )
    pulses = 0
    while not race.finished and race.frames < max_frames:
        held = trig = 0
        if auto:
            held, trig = auto_pad(race)
        elif mash_every > 0 and race.frames % mash_every == 0:
            trig = PAD_ACTION
        pulses += bool(trig)
        race.tick(held, trig)
    result = race.snapshot()
    result["mash_every"] = mash_every
    result["mash_pulses"] = pulses
    result["overlay"] = taiiku.OVERLAY_PATH
    result["rules"] = "tama_run"
    result["note"] = (
        "ball rolling runs the dump partner AI, recovery, rivals, placings, and rewards; "
        "rival stumbles use a host RNG seed"
    )
    if not race.finished:
        result["note"] = "ball rolling reached the host frame cap before the results"
    return result
