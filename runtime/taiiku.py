"""Rev 4 sports-day scavenger, spoon, three-legged, and ball-roll runs from TAIIKU.EXN.

Confirmed on the local Rev 4 dump: overlays load at 0x80132000.
`TAIIKU.EXN` reads sports-day text through 0x8018F000, reads the sports
stat at 0x800E625E, and runs the scavenger mash loop with pad trigger
bit 0x20. Signed 0x8015 offsets place the runner table at 0x80149508
and the CPU accel, speed, and finish tables in overlay data.
Spoon relay loads `SPOON.BIN` from LBA `0xB8B7`, uses the same sports
gain table, pad trigger `0x20`, and finish scroll 1921, and steers with
held-pad masks `0x5` and `0xA`. Three-legged race loads `NININ.BIN` from
LBA `0xB7C7`, scales step interval and vmax from the sports stat, and
reads pad trigger masks `0x5` and `0xA`. Ball rolling loads `TAMA.BIN`
from LBA `0xBA1E`, walks sprite 96 with held d-pad mask `0xF000`, and
mashes pad trigger `0x20` when the player is close to the ball. The
scavenger borrow walk uses EXE d-pad steps, pickup grid slots, and
pad trigger `0x20` after the dump 41-frame gate. The scavenger intro
mashes until scroll 320, borrow auto-scroll adds `0x18000` until 640,
and the return stretch mashes until scroll 1025 and the dump finish
check. After the return fade, overlay `0x3104` writes girl fields
`0x1C2` and `0x1BE`, then `0x1494` leaves the scavenger.
"""
from __future__ import annotations

import random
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

import disc
import exe

OVERLAY_PATH = "/CDROM/EXEDIR/TAIIKU.EXN"
OVERLAY_BASE = 0x80132000
TAI_TX_RAM = 0x8018F000
SPORTS_STAT = 0x800E625E
PAD_TRIG = 0x800E70D8
PAD_ACTION = 0x20
RUNNER_BASE = 0x80149508
GAIN_ADDR = 0x801494E4
VMAX_ADDR = 0x801494E8
CPU_ACCEL_ADDR = 0x80149AFC
CPU_VMAX_ADDR = 0x80149B08
CPU_THRESH_ADDR = 0x80149B14
GOAL_TBL_ADDR = 0x80149B5C
SPOON_CPU_ACCEL_ADDR = 0x8014A8FC
SPOON_CPU_VMAX_ADDR = 0x8014A908
SPOON_GOAL_TBL_ADDR = 0x8014A8F4
SPOON_POSE_NEUTRAL = 0x8014A7C4
SPOON_POSE_MASK_A = 0x8014A7D4
SPOON_POSE_MASK_5 = 0x8014A7E4
SPOON_LBA = 0xB8B7
NININ_LBA = 0xB7C7
TAMA_LBA = 0xBA1E
TAMA_RSIN = 0x800DD590
PAD_LEFT = 0x1000
PAD_DOWN = 0x2000
PAD_RIGHT = 0x4000
PAD_UP = 0x8000
EXE_PATH = "PSX.EXE"
NININ_GOAL_ADDR = 0x8014A618
NININ_CPU_ACCEL_ADDR = 0x8014A628
NININ_CPU_VMAX_ADDR = 0x8014A634
NININ_CPU_ADD_ADDR = 0x8014A640
NININ_CPU_STEP_ADDR = 0x8014A64C
NININ_CPU_RAND_ADDR = 0x8014A658
NININ_SPEED_FLOOR = -0x4000
NININ_CPU_IDLE_ACCEL = -1280
NININ_RECOVER = 30
NININ_START_WAIT = 50
PAD_MASK_5 = 0x5
PAD_MASK_A = 0xA
SPOON_STABLE = 3
RUNNER_STRIDE = 36
PRESS_WINDOW = 16
SPEED_WINDOW = 11
DECEL = -768
SPEED_FLOOR = -0x10000
HOLD_STEP = 0x8000
START_Y = -160
Y_MAX = -32
Y_MIN = -160
GOAL_SCROLL = 1921
FINISH_SLACK = 64
CPU_MID_Y = 320
NEW_GAME_SPORTS = 40
MAX_FRAMES = 20000

ACCEL_WORDS = (0x3C0E800E, 0x8DCE70D8, 0x31CF0020)
SPEED_WORD = 0x2DC1000B
INIT_WORD = 0x8442625E


class TaiikuError(Exception):
    pass


def overlay_offset(address: int) -> int:
    offset = address - OVERLAY_BASE
    if offset < 0:
        raise TaiikuError(f"overlay address before load base: {address:#x}")
    return offset


def signed_half(value: int) -> int:
    value &= 0xFFFF
    return value - 0x10000 if value >= 0x8000 else value


def high_half(fix: int) -> int:
    return signed_half((fix >> 16) & 0xFFFF)


def with_high_half(fix: int, half: int) -> int:
    return (fix & 0xFFFF) | ((half & 0xFFFF) << 16)


def read_words(data: bytes, address: int, count: int) -> list[int]:
    offset = overlay_offset(address)
    return [struct.unpack_from("<i", data, offset + index * 4)[0] for index in range(count)]


def read_halfs(data: bytes, address: int, count: int) -> list[int]:
    offset = overlay_offset(address)
    return [struct.unpack_from("<h", data, offset + index * 2)[0] for index in range(count)]


def ninin_gain(sports: int, flags: int = 0, partner: int = 0) -> tuple[int, int, int]:
    bits = flags & 0xF
    if (bits & 1) == 0 and (bits & 2):
        sports = sports >> 1
    if sports >= 180:
        step, vmax = 6, 0x00020000
    elif sports >= 100:
        step, vmax = 7, 0x0001E000
    elif sports >= 65:
        step, vmax = 8, 0x0001C000
    elif sports >= 30:
        step, vmax = 9, 0x0001A000
    else:
        step, vmax = 10, 0x00018000
    if partner:
        vmax -= 0x2000
    return step, vmax >> 3, vmax


def kari_gain(sports: int) -> tuple[int, int]:
    if sports >= 160:
        return 640, 0x00020000
    if sports >= 125:
        return 544, 0x0001E000
    if sports >= 100:
        return 448, 0x0001C000
    if sports >= 75:
        return 352, 0x0001A000
    return 256, 0x00018000


def load_overlay(image: disc.DiscImage) -> bytes:
    data = image.read_file(OVERLAY_PATH)
    accel = struct.unpack_from("<III", data, 0x4B94)
    if accel[0] != ACCEL_WORDS[0] or accel[1] != ACCEL_WORDS[1]:
        raise TaiikuError("TAIIKU scavenger accel signature missing")
    if struct.unpack_from("<I", data, 0x4BA0)[0] != ACCEL_WORDS[2]:
        raise TaiikuError("TAIIKU scavenger pad bit missing")
    if struct.unpack_from("<I", data, 0x4C28)[0] != SPEED_WORD:
        raise TaiikuError("TAIIKU scavenger speed signature missing")
    if struct.unpack_from("<I", data, 0x370C)[0] != INIT_WORD:
        raise TaiikuError("TAIIKU sports-stat read missing")
    text_ptr = struct.unpack_from("<II", data, 0x6E28)
    if text_ptr != (0x3C058018, 0x34A5F000):
        raise TaiikuError("TAIIKU sports-day text pointer missing")
    if struct.unpack_from("<I", data, 0x138CC)[0] != 0x240400B9:
        raise TaiikuError("TAIIKU spoon sector count missing")
    if struct.unpack_from("<I", data, 0x138D4)[0] != (0x34060000 | SPOON_LBA):
        raise TaiikuError("TAIIKU spoon LBA missing")
    if struct.unpack_from("<I", data, 0x144FC)[0] != INIT_WORD:
        raise TaiikuError("TAIIKU spoon sports-stat read missing")
    if struct.unpack_from("<I", data, 0x14D48)[0] != 0x3043000A:
        raise TaiikuError("TAIIKU spoon pad mask missing")
    if struct.unpack_from("<I", data, 0x10A94)[0] != 0x240400A1:
        raise TaiikuError("TAIIKU three-legged sector count missing")
    if struct.unpack_from("<I", data, 0x10A9C)[0] != (0x34060000 | NININ_LBA):
        raise TaiikuError("TAIIKU three-legged LBA missing")
    if struct.unpack_from("<I", data, 0x119D4)[0] != INIT_WORD:
        raise TaiikuError("TAIIKU three-legged sports-stat read missing")
    if struct.unpack_from("<I", data, 0x1223C)[0] != 0x304E0005:
        raise TaiikuError("TAIIKU three-legged pad mask missing")
    if struct.unpack_from("<I", data, 0x6F04)[0] != 0x240400B9:
        raise TaiikuError("TAIIKU ball-roll sector count missing")
    if struct.unpack_from("<I", data, 0x6F0C)[0] != (0x34060000 | TAMA_LBA):
        raise TaiikuError("TAIIKU ball-roll LBA missing")
    if struct.unpack_from("<I", data, 0xBA5C)[0] != 0x8484625E:
        raise TaiikuError("TAIIKU ball-roll sports-stat read missing")
    if struct.unpack_from("<I", data, 0xB1DC)[0] != 0x0C02B7DC:
        raise TaiikuError("TAIIKU ball-roll proximity helper missing")
    if struct.unpack_from("<I", data, 0x56B8)[0] != 0x0C0218CD:
        raise TaiikuError("TAIIKU borrow sprite copy missing")
    if struct.unpack_from("<I", data, 0x2CE4)[0] != 0x0C04DDAC:
        raise TaiikuError("TAIIKU borrow pickup call missing")
    if struct.unpack_from("<I", data, 0x3834)[0] != 0xAC2F2D64:
        raise TaiikuError("TAIIKU borrow hold flag missing")
    if struct.unpack_from("<I", data, 0x5738)[0] != 0x2DA10029:
        raise TaiikuError("TAIIKU borrow pickup gate missing")
    if struct.unpack_from("<I", data, 0x2740)[0] != 0x0C0218B4:
        raise TaiikuError("TAIIKU scavenger intro fade call missing")
    if struct.unpack_from("<I", data, 0x2834)[0] != 0x2B010140:
        raise TaiikuError("TAIIKU scavenger intro scroll gate missing")
    if struct.unpack_from("<I", data, 0x2B00)[0] != 0x34218000:
        raise TaiikuError("TAIIKU borrow auto-scroll step missing")
    if struct.unpack_from("<I", data, 0x2F88)[0] != 0x29C10401:
        raise TaiikuError("TAIIKU scavenger return scroll gate missing")
    if struct.unpack_from("<I", data, 0x3084)[0] != 0x0C021894:
        raise TaiikuError("TAIIKU scavenger return fade call missing")
    if struct.unpack_from("<I", data, 0x31D8)[0] != 0x0C0218B4:
        raise TaiikuError("TAIIKU scavenger results fade call missing")
    if struct.unpack_from("<I", data, 0x32AC)[0] != 0x854A0832:
        raise TaiikuError("TAIIKU scavenger results sprite Y read missing")
    if struct.unpack_from("<I", data, 0x340C)[0] != 0x0C011848:
        raise TaiikuError("TAIIKU scavenger results CD wait missing")
    if struct.unpack_from("<I", data, 0x3464)[0] != 0x0C021894:
        raise TaiikuError("TAIIKU scavenger results fade-out missing")
    if struct.unpack_from("<I", data, 0x3474)[0] != 0x906394DC:
        raise TaiikuError("TAIIKU scavenger results girl flag missing")
    if struct.unpack_from("<I", data, 0x35C4)[0] != 0x0C010A02:
        raise TaiikuError("TAIIKU scavenger results mode advance missing")
    if struct.unpack_from("<I", data, 0x1494)[0] != 0x3C0E800E:
        raise TaiikuError("TAIIKU scavenger aftermath missing")
    if struct.unpack_from("<I", data, 0x15FC)[0] != 0x0C010A02:
        raise TaiikuError("TAIIKU scavenger aftermath exit missing")
    if struct.unpack_from("<I", data, 0x5BBC)[0] != 0xA4390832:
        raise TaiikuError("TAIIKU scavenger result sprite Y write missing")
    if struct.unpack_from("<I", data, 0x6240)[0] != 0xA02794E0:
        raise TaiikuError("TAIIKU scavenger finish rank write missing")
    return data


class Runner:
    def __init__(self, lane: int) -> None:
        self.lane = lane
        self.active = 1
        self.cue = 0
        self.goal = 0
        self.tick = 0
        self.cnt0c = 0
        self.cnt0e = 0
        self.accel = 0
        self.press_cnt = 0
        self.speed = 0
        self.speed_cnt = 0
        self.pos = (lane * 8) << 16
        self.sprite_y = self.y

    @property
    def y(self) -> int:
        return high_half(self.pos)

    @y.setter
    def y(self, value: int) -> None:
        self.pos = with_high_half(self.pos, value)


class KariRace:
    def __init__(self, overlay: bytes, sports: int = NEW_GAME_SPORTS) -> None:
        self.overlay = overlay
        self.sports = sports
        self.gain, self.vmax = kari_gain(sports)
        self.cpu_accel = read_words(overlay, CPU_ACCEL_ADDR, 3)
        self.cpu_vmax = read_words(overlay, CPU_VMAX_ADDR, 3)
        self.cpu_thresh = read_halfs(overlay, CPU_THRESH_ADDR, 3)
        self.goal_tbl = read_halfs(overlay, GOAL_TBL_ADDR, 4)
        self.runners = [Runner(lane) for lane in range(4)]
        self.runners[0].y = START_Y
        self.btn = 0
        self.scrv = 0
        self.scroll = 0
        self.rank = [0, 0, 0, 0]
        self.frames = 0
        self.finished = False
        self.finish_x = [0, 0, 0, 0]
        self._publish_finish()

    @property
    def scrl_hi(self) -> int:
        return high_half(self.scroll)

    def _publish_finish(self) -> None:
        scroll = self.scrl_hi * 2
        self.finish_x = [value - scroll - 160 for value in self.goal_tbl]

    def count_inc(self) -> None:
        for runner in self.runners:
            runner.cnt0c = (runner.cnt0c + 1) & 0xFFFF
            runner.cnt0e = (runner.cnt0e + 1) & 0xFFFF
            runner.press_cnt += 1
            runner.speed_cnt += 1
        self.runners[0].tick = (self.runners[0].tick + 1) & 0xFF

    def player_accel(self, pad_trig: int) -> None:
        player = self.runners[0]
        if pad_trig & PAD_ACTION:
            self.btn = 1
        if player.press_cnt < PRESS_WINDOW:
            return
        if self.btn:
            if player.speed < 0:
                player.speed = 0
            player.accel = self.gain
        else:
            player.accel = DECEL
        player.press_cnt = 0
        self.btn = 0

    def player_speed(self) -> None:
        player = self.runners[0]
        if player.speed_cnt < SPEED_WINDOW:
            return
        speed = player.speed + player.accel
        if speed < SPEED_FLOOR:
            speed = SPEED_FLOOR
        player.speed = speed
        if self.vmax < speed:
            player.speed = self.vmax
        player.speed_cnt = 0

    def player_pos(self) -> None:
        player = self.runners[0]
        if player.accel < 0 or self.scrl_hi == 0:
            player.pos -= self.scrv
        else:
            player.pos += HOLD_STEP
        y = player.y
        if y >= Y_MAX + 1:
            y = Y_MAX
        if y < START_Y + 1:
            y = Y_MIN
        player.y = y

    def scroll_step(self) -> None:
        player = self.runners[0]
        scrv = self.scrv + player.accel
        if self.vmax < scrv:
            scrv = self.vmax
        if scrv < 0:
            scrv = 0
        elif player.accel < 0 and player.y < START_Y + 1:
            scrv = 0
        self.scroll += scrv
        self.scrv = scrv

    def cpu_speed(self) -> None:
        finish = self.finish_x[0]
        for index in range(3):
            runner = self.runners[index + 1]
            if runner.goal == 1:
                if finish + index * 8 + 328 < runner.y + 64:
                    runner.speed = 0
                    continue
            y = runner.y
            if not (y < self.cpu_thresh[index]) and runner.active == 0:
                runner.speed = 0
                runner.cue = 1
                continue
            if not (y < CPU_MID_Y) and runner.active == 0:
                runner.speed = (self.cpu_vmax[index] >> 1) + 1
                continue
            if runner.speed_cnt < SPEED_WINDOW:
                continue
            if runner.cue:
                continue
            if runner.goal:
                continue
            speed = runner.speed + runner.accel
            if speed < 0:
                speed = 0
            runner.speed = speed
            if self.cpu_vmax[index] < speed:
                runner.speed = self.cpu_vmax[index]
            runner.speed_cnt = 0

    def cpu_accel_set(self) -> None:
        for index in range(3):
            self.runners[index + 1].accel = self.cpu_accel[index]

    def cpu_pos(self) -> None:
        for index in range(3):
            runner = self.runners[index + 1]
            runner.pos += runner.speed
            sprite_y = runner.y - self.scrl_hi - 160
            reach = self.finish_x[0] + index * 8 + 8
            if reach < (runner.y - self.scrl_hi) - 96 and runner.goal == 0:
                slot = 0
                while slot < 4 and self.rank[slot] != 0:
                    slot += 1
                if slot < 4:
                    self.rank[slot] = index + 2
                runner.goal = 1
            runner.sprite_y = sprite_y

    def goal_check(self) -> bool:
        self._publish_finish()
        player = self.runners[0]
        if player.y + FINISH_SLACK >= self.finish_x[0]:
            slot = 0
            while slot < 4 and self.rank[slot] != 0:
                slot += 1
            if slot < 4:
                self.rank[slot] = 1
                slot += 1
            player.goal = 1
            while slot < 4:
                best = None
                best_y = None
                for index in range(3):
                    runner = self.runners[index + 1]
                    if runner.goal:
                        continue
                    if best is None or runner.y > best_y:
                        best = index
                        best_y = runner.y
                if best is None:
                    break
                self.runners[best + 1].goal = 1
                self.rank[slot] = best + 2
                slot += 1
            self.finished = True
            return True
        return False

    def tick(self, pad_trig: int = 0) -> dict:
        if self.finished:
            return self.snapshot()
        self.frames += 1
        self.count_inc()
        self.player_accel(pad_trig)
        self.player_speed()
        self.player_pos()
        self.scroll_step()
        self.cpu_accel_set()
        self.cpu_speed()
        self.cpu_pos()
        self.goal_check()
        return self.snapshot()

    def tick_borrow_scroll(self) -> None:
        self.frames += 1
        self.count_inc()
        self.cpu_accel_set()
        self.cpu_speed()
        self.cpu_pos()
        self.scroll = (self.scroll + BORROW_SCROLL_STEP) & 0xFFFFFFFF
        player = self.runners[0]
        player.y = player.y - 1
        if player.y < -175:
            player.y = -176
        self._publish_finish()

    def tick_borrow_hold(self) -> None:
        self.frames += 1
        self.count_inc()
        self.cpu_accel_set()
        self.cpu_speed()
        self.cpu_pos()
        self._publish_finish()

    def snapshot(self) -> dict:
        return {
            "frames": self.frames,
            "finished": self.finished,
            "sports": self.sports,
            "gain": self.gain,
            "vmax": self.vmax,
            "player_y": self.runners[0].y,
            "player_speed": self.runners[0].speed,
            "scroll": self.scrl_hi,
            "finish_x": self.finish_x[0],
            "rank": list(self.rank),
            "cpu_y": [runner.y for runner in self.runners[1:]],
            "goal_scroll": GOAL_SCROLL,
        }


BORROW_SCROLL_STEP = 0x18000
BORROW_SCROLL_GATE = 640
BORROW_PICKUP_GATE = 41
BORROW_HOLD = 255


def kari_pickup_slot(player_x: int, player_y: int) -> int | None:
    if player_y >= -48:
        band = 0
    elif player_y >= -64:
        band = 10
    elif player_y >= -80:
        band = 20
    else:
        band = 128
    left = -160
    right = -128
    probe = player_x + 11
    for column in range(10):
        if left < probe < right:
            return (band + column) & 0xFF
        left += 32
        right += 32
    return None


def kari_slot_point(slot: int) -> tuple[int, int]:
    row = slot // 10
    column = slot % 10
    target_x = -160 + column * 32 + 4
    target_y = (-40, -56, -72)[row]
    return target_x, target_y


class KariBorrow:
    def __init__(self, seed: int = 1) -> None:
        self.rng = random.Random(seed)
        self.scroll = 0
        self.state = 0
        self.player_x = 0
        self.player_y = 0
        self.step = 0
        self.pickup_timer = 0
        self.hold = BORROW_HOLD
        self.target = self._choose_target()
        self.place = self.rng.randrange(10)
        self.slot = None
        self.picked = False
        self.finished = False
        self.frames = 0
        self.hold_flag = BORROW_HOLD
        self.result_y = 0

    def _choose_target(self) -> int:
        while True:
            target = (self.rng.randrange(20) + 10) & 0xFF
            if target != 19:
                return target

    @property
    def scroll_hi(self) -> int:
        return high_half(self.scroll)

    def walk(self, held: int) -> None:
        if self.step == 0:
            self.step = 1
        step = self.step
        if held & 0xFF:
            step *= 2
        if held & 0x5000 == PAD_LEFT:
            self.player_y -= step
        elif held & 0x5000 == PAD_RIGHT:
            self.player_y += step
        if held & 0xA000 == PAD_DOWN:
            self.player_x += step
        elif held & 0xA000 == PAD_UP:
            self.player_x -= step
        if self.player_x > 140:
            self.player_x = 140
        if self.player_x < -150:
            self.player_x = -150
        if self.player_y < -100:
            self.player_y = -100
        if self.player_y > 100:
            self.player_y = 100

    def character_visible(self) -> bool:
        screen_x = 480 - self.scroll_hi
        return -207 <= screen_x < 321

    def tick(self, held: int = 0, trig: int = 0) -> dict:
        self.frames += 1
        if self.state == 0:
            self.pickup_timer = (self.pickup_timer + 1) & 0xFF
            self.scroll = (self.scroll + BORROW_SCROLL_STEP) & 0xFFFFFFFF
            if self.scroll_hi >= BORROW_SCROLL_GATE:
                self.state = 1
            return self.snapshot()
        if self.state == 1:
            self.walk(held)
            self.pickup_timer = (self.pickup_timer + 1) & 0xFF
            if trig & PAD_ACTION and self.pickup_timer >= BORROW_PICKUP_GATE:
                self.slot = kari_pickup_slot(self.player_x, self.player_y)
                if self.slot == self.target and self.hold != 1:
                    self.picked = True
                    self.state = 2
                else:
                    self.pickup_timer = 0
            return self.snapshot()
        if self.character_visible() and self.hold == BORROW_HOLD:
            self.hold_flag = 255
            self.result_y = (self.place * 32 - self.scroll_hi + 480) & 0xFFFF
            if self.result_y >= 0x8000:
                self.result_y -= 0x10000
            self.finished = True
        return self.snapshot()

    def snapshot(self) -> dict:
        return {
            "frames": self.frames,
            "state": self.state,
            "scroll": self.scroll_hi,
            "player_x": self.player_x,
            "player_y": self.player_y,
            "target": self.target,
            "slot": self.slot,
            "picked": self.picked,
            "finished": self.finished,
            "place": self.place,
            "result_y": self.result_y,
        }


def kari_borrow_auto_pad(borrow: KariBorrow) -> tuple[int, int]:
    if borrow.state != 1:
        return 0, 0
    target_x, target_y = kari_slot_point(borrow.target)
    held = 0
    if borrow.player_x > target_x:
        held |= PAD_UP
    elif borrow.player_x < target_x:
        held |= PAD_DOWN
    if borrow.player_y > target_y:
        held |= PAD_LEFT
    elif borrow.player_y < target_y:
        held |= PAD_RIGHT
    trig = 0
    if (
        borrow.pickup_timer >= BORROW_PICKUP_GATE
        and kari_pickup_slot(borrow.player_x, borrow.player_y) == borrow.target
    ):
        trig = PAD_ACTION
    return held, trig


def run_borrow(
    max_frames: int = MAX_FRAMES,
    auto: bool = True,
    seed: int = 1,
) -> dict:
    borrow = KariBorrow(seed)
    while not borrow.finished and borrow.frames < max_frames:
        held = 0
        trig = 0
        if auto:
            held, trig = kari_borrow_auto_pad(borrow)
        borrow.tick(held, trig)
    result = borrow.snapshot()
    result["rules"] = "scavenger_borrow"
    result["note"] = (
        "scavenger borrow walk uses dump EXE steps, pickup slots, and "
        "pad trigger 0x20; target choice uses a host RNG seed"
    )
    if not borrow.finished:
        result["note"] = "scavenger borrow reached the host frame cap before the dump finish check"
    return result


INTRO_SCROLL_GATE = 320
RETURN_SCROLL_GATE = 1025
INTRO_WAIT = 91
FADE_IN_STEP = 4
FADE_IN_GATE = 126
FADE_IN_DONE = 128
FADE_OUT_GATE = 3
RESULT_WAIT = 121
RESULT_Y_GATE = -159
GIRL_STRIDE = 56
GIRL_INIT_COUNT = 16
GIRL_RESULT_COUNT = 13
GIRL_1C2_START = 50
GIRL_1BE_START = 0
RESULT_MAP_ADDR = 0x80149858
RESULT_GIRL_ADDR = 0x801497C4
NEW_GAME_ELIGIBLE = (0, 12)


class ExeFade:
    def __init__(self) -> None:
        self.clock = 0
        self.mark = 0
        self.fade = 0

    def elapsed(self) -> int:
        return self.clock - self.mark

    def reset(self) -> None:
        self.mark = self.clock

    def fade_in(self) -> int:
        if self.elapsed() == 0:
            return 0
        if self.fade < FADE_IN_GATE:
            self.fade = (self.fade + FADE_IN_STEP) & 0xFF
            self.reset()
            return 0
        self.fade = FADE_IN_DONE
        return 1

    def fade_out(self) -> int:
        if self.elapsed() == 0:
            return 0
        if self.fade < FADE_OUT_GATE:
            self.fade = 0
            return 1
        self.fade = (self.fade - FADE_IN_STEP) & 0xFF
        self.reset()
        return 0


def new_game_girls() -> list[dict]:
    girls = []
    for girl_id in range(GIRL_INIT_COUNT):
        girls.append(
            {
                "id": girl_id,
                "field_1c2": GIRL_1C2_START,
                "field_1be": GIRL_1BE_START,
                "eligible": girl_id in NEW_GAME_ELIGIBLE,
            }
        )
    return girls


def kari_new_game_94ec(overlay: bytes) -> int:
    mapping = read_halfs(overlay, RESULT_MAP_ADDR, 12)
    eligible = [girl_id for girl_id in range(11) if girl_id in NEW_GAME_ELIGIBLE]
    if not eligible:
        raise TaiikuError("TAIIKU scavenger new-game girl picker has no eligible girl")
    return mapping[eligible[0]]


def apply_scavenger_results(
    girls: list[dict],
    flag_94dc: int,
    flag_94ec: int,
    flag_94e0: int,
    flag_94e1: int,
    girl_table: list[int],
) -> dict:
    if flag_94dc < 11:
        girls[flag_94dc]["field_1c2"] += 2
        girl_id = flag_94dc
        delta_1c2 = 2
    else:
        girl_id = girl_table[flag_94ec]
        girls[girl_id]["field_1c2"] += 1
        delta_1c2 = 1
    if flag_94e0 == 1:
        delta_1be = 6
    elif flag_94e1 == 1:
        delta_1be = 3
    else:
        delta_1be = 0
    if delta_1be:
        for girl_id_bonus in range(GIRL_RESULT_COUNT):
            girls[girl_id_bonus]["field_1be"] += delta_1be
    return {
        "girl_id": girl_id,
        "delta_1c2": delta_1c2,
        "delta_1be": delta_1be,
        "field_1c2": girls[girl_id]["field_1c2"],
        "field_1be": [girls[index]["field_1be"] for index in range(GIRL_RESULT_COUNT)],
    }


class KariHunt:
    def __init__(
        self,
        overlay: bytes,
        sports: int = NEW_GAME_SPORTS,
        seed: int = 1,
    ) -> None:
        self.overlay = overlay
        self.race = KariRace(overlay, sports)
        self.borrow = KariBorrow(seed)
        self.fade = ExeFade()
        self.fade.reset()
        self.phase = "fade_in"
        self.intro_state = 0
        self.return_state = 0
        self.results_state = 0
        self.aftermath_state = 0
        self.frames = 0
        self.finished = False
        self.intro_finished = False
        self.borrow_finished = False
        self.return_finished = False
        self.results_finished = False
        self.aftermath_finished = False
        self.girls = new_game_girls()
        self.flag_94dc = 255
        self.flag_94ec = kari_new_game_94ec(overlay)
        self.flag_94e0 = 0
        self.flag_94e1 = 0
        self.girl_table = read_words(overlay, RESULT_GIRL_ADDR, 12)
        self.result_y = [0, 0, 0, 0]
        self.cd_ready = False
        self.stats_applied = False
        self.result_girl = None
        self.result_delta_1c2 = 0
        self.result_delta_1be = 0

    def tick(self, held: int = 0, trig: int = 0, pad: int = 0) -> dict:
        if self.finished:
            return self.snapshot()
        self.frames += 1
        self.fade.clock += 1
        if self.phase == "fade_in":
            if self.fade.fade_in():
                self.fade.reset()
                self.phase = "wait91"
            return self.snapshot()
        if self.phase == "wait91":
            if self.fade.elapsed() >= INTRO_WAIT:
                self.phase = "intro_run"
            return self.snapshot()
        if self.phase == "intro_run":
            self.race.tick(pad)
            if self.race.scrl_hi >= INTRO_SCROLL_GATE:
                self.intro_finished = True
                self.borrow.scroll = self.race.scroll
                self.phase = "borrow"
            return self.snapshot()
        if self.phase == "borrow":
            self._tick_borrow(held, trig)
            return self.snapshot()
        if self.phase == "return_run":
            self.race.tick(pad)
            if self.return_state == 0 and self.race.scrl_hi >= RETURN_SCROLL_GATE:
                self.return_state = 1
            if self.return_state == 1 and self.race.finished:
                self.return_state = 2
                self.flag_94e0 = 1
                self.fade.reset()
                self.phase = "fade_out"
            return self.snapshot()
        if self.phase == "fade_out":
            if self.fade.fade_out():
                self.return_finished = True
                self.flag_94dc = 255
                self.result_y = [
                    self.borrow.result_y,
                    self.race.runners[1].sprite_y,
                    self.race.runners[2].sprite_y,
                    self.race.runners[3].sprite_y,
                ]
                self.results_state = 0
                self.fade.reset()
                self.phase = "results"
            return self.snapshot()
        if self.phase == "results":
            self._tick_results()
            return self.snapshot()
        self._tick_aftermath()
        return self.snapshot()

    def _tick_borrow(self, held: int, trig: int) -> None:
        if self.borrow.state == 0:
            self.race.tick_borrow_scroll()
            self.borrow.scroll = self.race.scroll
            self.borrow.frames += 1
            self.borrow.pickup_timer = (self.borrow.pickup_timer + 1) & 0xFF
            if self.race.scrl_hi >= BORROW_SCROLL_GATE:
                self.borrow.state = 1
            return
        self.race.tick_borrow_hold()
        self.borrow.scroll = self.race.scroll
        self.borrow.tick(held, trig)
        if self.borrow.finished:
            self.borrow_finished = True
            self.flag_94dc = 255
            self.phase = "return_run"

    def _tick_results(self) -> None:
        if self.results_state == 0:
            self.fade.reset()
            self.results_state = 1
            return
        if self.results_state == 1:
            if self.fade.fade_in():
                self.cd_ready = True
                self.results_state = 2
            return
        if self.results_state == 2:
            if all(value >= RESULT_Y_GATE for value in self.result_y):
                self.fade.reset()
                self.results_state = 3
            return
        if self.results_state == 3:
            if self.fade.elapsed() >= RESULT_WAIT:
                self.results_state = 4
            return
        if self.results_state == 4:
            if self.cd_ready:
                self.fade.reset()
                self.results_state = 5
            return
        if self.results_state == 5:
            if self.fade.elapsed() >= RESULT_WAIT:
                self.fade.reset()
                self.results_state = 6
            return
        if self.fade.fade_out():
            applied = apply_scavenger_results(
                self.girls,
                self.flag_94dc,
                self.flag_94ec,
                self.flag_94e0,
                self.flag_94e1,
                self.girl_table,
            )
            self.stats_applied = True
            self.result_girl = applied["girl_id"]
            self.result_delta_1c2 = applied["delta_1c2"]
            self.result_delta_1be = applied["delta_1be"]
            self.results_finished = True
            self.aftermath_state = 0
            self.phase = "aftermath"

    def _tick_aftermath(self) -> None:
        if self.aftermath_state < 6:
            self.aftermath_state += 1
            return
        self.aftermath_finished = True
        self.finished = True

    def snapshot(self) -> dict:
        race = self.race.snapshot()
        borrow = self.borrow.snapshot()
        race.update(
            {
                "frames": self.frames,
                "finished": self.finished,
                "phase": self.phase,
                "intro_state": self.intro_state,
                "return_state": self.return_state,
                "intro_finished": self.intro_finished,
                "borrow_finished": self.borrow_finished,
                "return_finished": self.return_finished,
                "results_finished": self.results_finished,
                "aftermath_finished": self.aftermath_finished,
                "results_state": self.results_state,
                "aftermath_state": self.aftermath_state,
                "borrow_frames": borrow["frames"],
                "borrow_target": borrow["target"],
                "borrow_state": borrow["state"],
                "player_x": borrow["player_x"],
                "player_y_walk": borrow["player_y"],
                "fade": self.fade.fade,
                "flag_94dc": self.flag_94dc,
                "flag_94ec": self.flag_94ec,
                "flag_94e0": self.flag_94e0,
                "flag_94e1": self.flag_94e1,
                "result_y": list(self.result_y),
                "result_girl": self.result_girl,
                "result_delta_1c2": self.result_delta_1c2,
                "result_delta_1be": self.result_delta_1be,
                "girl_1c2": self.girls[self.result_girl]["field_1c2"]
                if self.result_girl is not None
                else self.girls[0]["field_1c2"],
                "girl_1be": [girl["field_1be"] for girl in self.girls[:GIRL_RESULT_COUNT]],
            }
        )
        return race


def run_scavenger(
    image: disc.DiscImage,
    sports: int = NEW_GAME_SPORTS,
    mash_every: int = 8,
    max_frames: int = MAX_FRAMES,
    auto_borrow: bool = True,
) -> dict:
    overlay = load_overlay(image)
    hunt = KariHunt(overlay, sports)
    mash_pulses = 0
    while not hunt.finished and hunt.frames < max_frames:
        held = 0
        trig = 0
        pad = 0
        if hunt.phase == "borrow" and auto_borrow:
            held, trig = kari_borrow_auto_pad(hunt.borrow)
        elif hunt.phase in ("intro_run", "return_run") and mash_every > 0:
            if hunt.race.frames % mash_every == 0:
                pad = PAD_ACTION
                mash_pulses += 1
        hunt.tick(held, trig, pad)
    result = hunt.snapshot()
    result["mash_every"] = mash_every
    result["mash_pulses"] = mash_pulses
    result["overlay"] = OVERLAY_PATH
    result["cpu_accel"] = list(hunt.race.cpu_accel)
    result["cpu_vmax"] = list(hunt.race.cpu_vmax)
    result["cpu_thresh"] = list(hunt.race.cpu_thresh)
    result["goal_tbl"] = list(hunt.race.goal_tbl)
    result["rules"] = "scavenger_intro_borrow_return_results"
    result["note"] = (
        "scavenger intro, borrow walk, return stretch, results, and aftermath "
        "use dump TAIIKU flow; target and 94D8 use a host RNG seed"
    )
    if not hunt.intro_finished:
        result["note"] = "scavenger intro reached the host frame cap before scroll 320"
    elif not hunt.borrow_finished:
        result["note"] = "scavenger borrow reached the host frame cap before the dump finish check"
    elif not hunt.return_finished:
        result["note"] = "scavenger return reached the host frame cap before the dump finish check"
    elif not hunt.results_finished:
        result["note"] = "scavenger results reached the host frame cap before the dump stat writes"
    elif not hunt.finished:
        result["note"] = "scavenger aftermath reached the host frame cap before the dump exit"
    return result


class SpoonRace:
    def __init__(self, overlay: bytes, sports: int = NEW_GAME_SPORTS) -> None:
        self.overlay = overlay
        self.sports = sports
        self.gain, self.vmax = kari_gain(sports)
        self.cpu_accel = read_words(overlay, SPOON_CPU_ACCEL_ADDR, 3)
        self.cpu_vmax = read_words(overlay, SPOON_CPU_VMAX_ADDR, 3)
        self.goal_tbl = read_halfs(overlay, SPOON_GOAL_TBL_ADDR, 4)
        self.pose_neutral = read_halfs(overlay, SPOON_POSE_NEUTRAL, 8)
        self.pose_mask_a = read_halfs(overlay, SPOON_POSE_MASK_A, 8)
        self.pose_mask_5 = read_halfs(overlay, SPOON_POSE_MASK_5, 8)
        self.runners = [Runner(lane) for lane in range(4)]
        self.runners[0].y = START_Y
        self.btn = 0
        self.drop = 0
        self.pose = 0
        self.pose_timer = 0
        self.wobble = 0
        self.pose_state = 0
        self.scrv = 0
        self.scroll = 0
        self.rank = [0, 0, 0, 0]
        self.frames = 0
        self.finished = False
        self.finish_x = [0, 0, 0, 0]
        self._publish_finish()

    @property
    def scrl_hi(self) -> int:
        return high_half(self.scroll)

    def _publish_finish(self) -> None:
        scroll = self.scrl_hi * 2
        self.finish_x = [value - scroll - 160 for value in self.goal_tbl]

    def count_inc(self) -> None:
        player = self.runners[0]
        player.speed_cnt += 1
        player.press_cnt += 1
        self.pose_timer += 1
        self.wobble = (self.wobble + 1) & 0xFFFF
        for runner in self.runners[1:]:
            runner.speed_cnt += 1
            runner.cnt0e = (runner.cnt0e + 1) & 0xFFFF

    def player_accel(self, pad_trig: int) -> None:
        player = self.runners[0]
        if self.drop:
            player.accel = DECEL
            return
        if pad_trig & PAD_ACTION:
            self.btn = 1
        if player.press_cnt < PRESS_WINDOW:
            return
        if self.btn:
            if player.speed < 0:
                player.speed = 0
            player.accel = self.gain
        else:
            player.accel = DECEL
        player.press_cnt = 0
        self.btn = 0

    def player_speed(self) -> None:
        player = self.runners[0]
        if player.speed_cnt < SPEED_WINDOW:
            return
        speed = player.speed + player.accel
        if speed < SPEED_FLOOR:
            speed = SPEED_FLOOR
        player.speed = speed
        if self.vmax < speed:
            player.speed = self.vmax
        player.speed_cnt = 0

    def player_pos(self) -> None:
        player = self.runners[0]
        if self.pose_state != SPOON_STABLE:
            skip = False
            if self.drop and self.scrv == 0:
                skip = True
            if not skip:
                if player.accel < 0 or self.scrl_hi == 0:
                    player.pos -= self.scrv
                else:
                    player.pos += HOLD_STEP
        y = player.y
        if y >= Y_MAX + 1:
            y = Y_MAX
        if y < START_Y + 1:
            y = Y_MIN
        player.y = y

    def balance_step(self) -> None:
        player = self.runners[0]
        if self.scrv == 0:
            self.pose = 0
            return
        if self.pose_timer < 6:
            return
        if player.accel > 0 or (self.pose_timer >= 11 and player.speed != 0):
            if self.pose < 7:
                self.pose += 1
            else:
                self.pose = 2
            self.pose_timer = 0

    def direction(self, pad_held: int) -> None:
        if self.drop:
            return
        self.balance_step()
        pose = self.pose if self.pose < 8 else 7
        mask_a = pad_held & PAD_MASK_A
        mask_5 = pad_held & PAD_MASK_5
        if mask_a and not mask_5:
            if self.wobble >= 21 and self.scrv > 0:
                self.wobble = 0
            self.pose_state = self.pose_mask_a[pose]
            return
        if mask_5 and not mask_a:
            if self.wobble >= 21 and self.scrv > 0:
                self.wobble = 0
            self.pose_state = self.pose_mask_5[pose]
            return
        self.pose_state = self.pose_neutral[pose]

    def scroll_step(self) -> None:
        player = self.runners[0]
        scrv = self.scrv + player.accel
        if self.vmax < scrv:
            scrv = self.vmax
        if scrv < 0:
            scrv = 0
        elif player.accel < 0 and player.y < START_Y + 1:
            scrv = 0
        self.scroll += scrv
        self.scrv = scrv

    def cpu_accel_set(self) -> None:
        for index in range(3):
            runner = self.runners[index + 1]
            if runner.goal:
                runner.accel = -0x4000
            else:
                runner.accel = self.cpu_accel[index]

    def cpu_speed(self) -> None:
        finish = self.finish_x[0]
        for index in range(3):
            runner = self.runners[index + 1]
            sprite_y = runner.y - self.scrl_hi - 160
            if runner.goal == 1:
                if finish + 320 < sprite_y:
                    runner.speed = 0
                    continue
            if runner.speed_cnt < SPEED_WINDOW:
                continue
            speed = runner.speed + runner.accel
            if speed < 0:
                speed = 0
            runner.speed = speed
            if self.cpu_vmax[index] < speed:
                runner.speed = self.cpu_vmax[index]
            runner.speed_cnt = 0

    def cpu_pos(self) -> None:
        for index in range(3):
            runner = self.runners[index + 1]
            runner.pos += runner.speed
            sprite_y = runner.y - self.scrl_hi - 160
            reach = self.finish_x[0] + index * 8 + 8
            if reach < sprite_y + 64 and runner.goal == 0:
                slot = 0
                while slot < 4 and self.rank[slot] != 0:
                    slot += 1
                if slot < 4:
                    self.rank[slot] = index + 2
                runner.goal = 1
            runner.sprite_y = sprite_y

    def goal_check(self) -> bool:
        self._publish_finish()
        player = self.runners[0]
        if player.y + FINISH_SLACK >= self.finish_x[0]:
            slot = 0
            while slot < 4 and self.rank[slot] != 0:
                slot += 1
            if slot < 4:
                self.rank[slot] = 1
                slot += 1
            player.goal = 1
            while slot < 4:
                best = None
                best_y = None
                for index in range(3):
                    runner = self.runners[index + 1]
                    if runner.goal:
                        continue
                    if best is None or runner.y > best_y:
                        best = index
                        best_y = runner.y
                if best is None:
                    break
                self.runners[best + 1].goal = 1
                self.rank[slot] = best + 2
                slot += 1
            self.finished = True
            return True
        return False

    def tick(self, pad_trig: int = 0, pad_held: int = 0) -> dict:
        if self.finished:
            return self.snapshot()
        self.frames += 1
        self.count_inc()
        self.player_accel(pad_trig)
        self.player_speed()
        self.player_pos()
        self.direction(pad_held)
        self.scroll_step()
        self.cpu_accel_set()
        self.cpu_speed()
        self.cpu_pos()
        self.goal_check()
        return self.snapshot()

    def snapshot(self) -> dict:
        return {
            "frames": self.frames,
            "finished": self.finished,
            "sports": self.sports,
            "gain": self.gain,
            "vmax": self.vmax,
            "player_y": self.runners[0].y,
            "player_speed": self.runners[0].speed,
            "scroll": self.scrl_hi,
            "finish_x": self.finish_x[0],
            "rank": list(self.rank),
            "cpu_y": [runner.y for runner in self.runners[1:]],
            "pose": self.pose,
            "pose_state": self.pose_state,
            "goal_scroll": GOAL_SCROLL,
        }


def run_spoon(
    image: disc.DiscImage,
    sports: int = NEW_GAME_SPORTS,
    mash_every: int = 8,
    max_frames: int = MAX_FRAMES,
    steer: int = 0,
) -> dict:
    overlay = load_overlay(image)
    race = SpoonRace(overlay, sports)
    held_pulses = 0
    while not race.finished and race.frames < max_frames:
        pad_trig = 0
        if mash_every > 0 and race.frames % mash_every == 0:
            pad_trig = PAD_ACTION
            held_pulses += 1
        race.tick(pad_trig, steer)
    result = race.snapshot()
    result["mash_every"] = mash_every
    result["mash_pulses"] = held_pulses
    result["steer"] = steer
    result["overlay"] = OVERLAY_PATH
    result["cpu_accel"] = list(race.cpu_accel)
    result["cpu_vmax"] = list(race.cpu_vmax)
    result["goal_tbl"] = list(race.goal_tbl)
    result["rules"] = "spoon_run"
    result["note"] = (
        "spoon run uses dump TAIIKU physics; pad masks 0x5 and 0xA steer the spoon"
    )
    if not race.finished:
        result["note"] = "spoon run reached the host frame cap before the dump finish check"
    return result


class NininCpu:
    def __init__(self, lane: int) -> None:
        self.lane = lane
        self.state = 0
        self.ready = 0
        self.step_timer = 0
        self.accel = 0
        self.speed = 0
        self.speed_cnt = 0
        self.pos = (8 * (lane + 1)) << 16
        self.recover = 0
        self.active = 1
        self.goal = 0
        self.remain_y = 0

    @property
    def y(self) -> int:
        return high_half(self.pos)


class NininRace:
    def __init__(
        self,
        overlay: bytes,
        sports: int = NEW_GAME_SPORTS,
        flags: int = 0,
        partner: int = 0,
        seed: int = 1,
    ) -> None:
        self.overlay = overlay
        self.sports = sports
        self.partner = partner
        self.rng = random.Random(seed)
        self.step_need, self.gain, self.vmax = ninin_gain(sports, flags, partner)
        self.goal_tbl = read_halfs(overlay, NININ_GOAL_ADDR, 4)
        self.cpu_accel = read_words(overlay, NININ_CPU_ACCEL_ADDR, 3)
        self.cpu_vmax = read_words(overlay, NININ_CPU_VMAX_ADDR, 3)
        self.cpu_add = read_words(overlay, NININ_CPU_ADD_ADDR, 3)
        self.cpu_step = read_words(overlay, NININ_CPU_STEP_ADDR, 3)
        self.cpu_rand = read_halfs(overlay, NININ_CPU_RAND_ADDR, 3)
        self.remain = [0x007E0000, 0x007F0000, 0x007D0000]
        self.cpus = [NininCpu(lane) for lane in range(3)]
        self.state = 0
        self.ready = 0
        self.step_timer = 0
        self.accel = 0
        self.speed = 0
        self.speed_cnt = 0
        self.pos = START_Y << 16
        self.wait_cnt = 0
        self.pair_cnt = 0
        self.window = 1
        self.first = 0
        self.sprite = 45 if partner == 0 else 57
        self.scroll_cnt = 0
        self.scrv = 0
        self.scroll = 0
        self.rank = [0, 0, 0, 0]
        self.frames = 0
        self.finished = False
        self.finish_x = [0, 0, 0, 0]
        self._publish()

    @property
    def y(self) -> int:
        return high_half(self.pos)

    @y.setter
    def y(self, value: int) -> None:
        self.pos = with_high_half(self.pos, value)

    @property
    def scrl_hi(self) -> int:
        return high_half(self.scroll)

    def _publish(self) -> None:
        scroll = self.scrl_hi
        self.finish_x = [value - scroll - 160 for value in self.goal_tbl]

    def count_inc(self) -> None:
        self.step_timer += 1
        self.speed_cnt += 1
        self.pair_cnt = (self.pair_cnt + 1) & 0xFFFF
        self.wait_cnt = (self.wait_cnt + 1) & 0xFFFF
        self.scroll_cnt = (self.scroll_cnt + 1) & 0xFF
        for cpu in self.cpus:
            cpu.step_timer += 1
            cpu.speed_cnt += 1
            cpu.recover = (cpu.recover + 1) & 0xFFFF

    def player_accel(self) -> None:
        self.accel = self.gain if self.window else -self.gain

    def player_speed(self) -> None:
        if self.speed_cnt < SPEED_WINDOW:
            return
        speed = self.speed + self.accel
        if speed < NININ_SPEED_FLOOR:
            speed = NININ_SPEED_FLOOR
        self.speed = speed
        if self.vmax < speed:
            self.speed = self.vmax
        self.speed_cnt = 0

    def player_pos(self) -> None:
        if self.accel < 0 or self.scrl_hi == 0:
            if self.scrv != 0:
                self.pos -= self.scrv
        else:
            self.pos += self.vmax >> 2
        y = self.y
        if y >= Y_MAX + 1:
            y = Y_MAX
        if y < START_Y + 1:
            y = Y_MIN
        self.y = y

    def step_advance(self) -> None:
        if not (self.step_need < self.step_timer):
            return
        if self.window == 0:
            return
        if self.state < 9:
            state = self.state + 1
        else:
            state = 2
        self.step_timer = 0
        self.state = state
        if state == 6:
            self.ready = 1
            self.sprite = 46

    def _complete_pair(self) -> None:
        self.window = 0
        self.pair_cnt = 0
        self.ready = 0
        self.speed = 0
        self.first = 0
        self.sprite = 17 if self.partner else 16

    def _miss_pair(self) -> None:
        self.first = 0
        self.window = 0
        self.pair_cnt = 0
        self.ready = 0
        self.speed = 0
        self.sprite = 15 if self.partner else 6

    def pad_input(self, pad_trig: int) -> None:
        state = self.state
        if 2 <= state < 6:
            if pad_trig & PAD_MASK_5:
                self.first = 1
            if (pad_trig & PAD_MASK_A) and self.window:
                self._complete_pair()
        elif 6 <= state < 10:
            if pad_trig & PAD_MASK_A:
                self.first = 1
            if (pad_trig & PAD_MASK_5) and self.window:
                self._complete_pair()
        if (
            self.step_timer == 0
            and state in (5, 9)
            and self.ready == 1
            and self.first == 0
            and self.window
        ):
            self._miss_pair()
        if self.window:
            return
        if self.pair_cnt < NININ_RECOVER:
            return
        self.first = 0
        self.window = 1
        self.wait_cnt = 0
        self.state = 0
        self.sprite = 57 if self.partner else 45

    def scroll_step(self) -> None:
        if self.scroll_cnt >= SPEED_WINDOW:
            self.scrv += self.accel
            self.scroll_cnt = 0
        if self.vmax < self.scrv:
            self.scrv = self.vmax
        if self.scrv < 0:
            self.scrv = 0
        if self.sprite in (45, 57):
            self.scrv = 0
        self.scroll += self.scrv

    def cpu_accel_set(self) -> None:
        for index, cpu in enumerate(self.cpus):
            cpu.accel = self.cpu_accel[index] if cpu.active else NININ_CPU_IDLE_ACCEL

    def cpu_speed(self) -> None:
        for index, cpu in enumerate(self.cpus):
            if cpu.speed_cnt < SPEED_WINDOW:
                continue
            speed = cpu.speed + cpu.accel
            if speed < 0:
                speed = 0
            cpu.speed = speed
            if self.cpu_vmax[index] < speed:
                cpu.speed = self.cpu_vmax[index]
            cpu.speed_cnt = 0

    def cpu_pos(self) -> None:
        self._publish()
        for index, cpu in enumerate(self.cpus):
            cpu.pos += cpu.speed
            if self.remain[index] > 0:
                cpu.pos += self.cpu_add[index]
                self.remain[index] -= self.cpu_add[index]
            sprite_y = cpu.y - self.scrl_hi - 160
            reach = self.finish_x[0] + index * 8 + 8
            if reach < sprite_y - 96 and cpu.goal == 0:
                slot = 0
                while slot < 4 and self.rank[slot] != 0:
                    slot += 1
                if slot < 4:
                    self.rank[slot] = index + 2
                cpu.goal = 1
            cpu.remain_y = sprite_y

    def cpu_anim(self) -> None:
        for index, cpu in enumerate(self.cpus):
            if not (self.cpu_step[index] < cpu.step_timer):
                if cpu.state == 6:
                    cpu.ready = 1
                continue
            if cpu.active != 1:
                if cpu.state == 6:
                    cpu.ready = 1
                continue
            if cpu.state < 9:
                cpu.state += 1
            else:
                cpu.state = 2
            cpu.step_timer = 0
            if cpu.state == 6:
                cpu.ready = 1

    def cpu_stumble(self) -> None:
        for index, cpu in enumerate(self.cpus):
            if cpu.step_timer != 0:
                continue
            if cpu.state not in (2, 6):
                continue
            if cpu.active != 1:
                continue
            if (self.rng.randrange(0x8000) & 0xFF) <= self.cpu_rand[index]:
                continue
            if cpu.ready != 1:
                continue
            cpu.active = 0
            cpu.recover = 0
            cpu.speed = 0
        for cpu in self.cpus:
            if cpu.active:
                continue
            if cpu.recover < NININ_RECOVER:
                continue
            cpu.active = 1
            cpu.recover = 0
            cpu.state = 0
            cpu.ready = 0

    def _next_cpu(self) -> int:
        best = 0
        best_y = None
        for index, cpu in enumerate(self.cpus):
            y = -3840 if cpu.goal else cpu.y
            if best_y is None or y > best_y:
                best = index
                best_y = y
        self.cpus[best].goal = 1
        return best + 2

    def goal_check(self) -> bool:
        self._publish()
        if self.y + FINISH_SLACK < self.finish_x[0]:
            return False
        slot = 0
        while slot < 4 and self.rank[slot] != 0:
            slot += 1
        if slot < 4:
            self.rank[slot] = 1
            slot += 1
        while slot < 4:
            self.rank[slot] = self._next_cpu()
            slot += 1
        self.finished = True
        return True

    def tick(self, pad_trig: int = 0) -> dict:
        if self.finished:
            return self.snapshot()
        self.frames += 1
        self.count_inc()
        if self.sprite in (45, 57):
            if self.wait_cnt >= NININ_START_WAIT:
                self.sprite = 47
        else:
            self.player_accel()
            self.player_speed()
            self.player_pos()
            self.step_advance()
            self.pad_input(pad_trig)
        self.cpu_accel_set()
        self.cpu_speed()
        self.cpu_pos()
        self.cpu_anim()
        self.cpu_stumble()
        self.scroll_step()
        self.goal_check()
        return self.snapshot()

    def snapshot(self) -> dict:
        return {
            "frames": self.frames,
            "finished": self.finished,
            "sports": self.sports,
            "gain": self.gain,
            "vmax": self.vmax,
            "step": self.step_need,
            "player_y": self.y,
            "player_speed": self.speed,
            "scroll": self.scrl_hi,
            "finish_x": self.finish_x[0],
            "rank": list(self.rank),
            "cpu_y": [cpu.y for cpu in self.cpus],
            "state": self.state,
            "window": self.window,
            "goal_scroll": self.goal_tbl[0],
        }


def ninin_auto_pad(race: NininRace) -> int:
    if not race.window:
        return 0
    if race.state == 4:
        return PAD_MASK_5 | PAD_MASK_A
    if race.state == 8:
        return PAD_MASK_5 | PAD_MASK_A
    return 0


def run_ninin(
    image: disc.DiscImage,
    sports: int = NEW_GAME_SPORTS,
    mash_every: int = 8,
    max_frames: int = MAX_FRAMES,
    seed: int = 1,
    auto: bool = True,
) -> dict:
    overlay = load_overlay(image)
    race = NininRace(overlay, sports, seed=seed)
    pulses = 0
    while not race.finished and race.frames < max_frames:
        pad = 0
        if auto:
            pad = ninin_auto_pad(race)
        elif mash_every > 0 and race.frames % mash_every == 0:
            pad = PAD_MASK_5 | PAD_MASK_A
        if pad:
            pulses += 1
        race.tick(pad)
    result = race.snapshot()
    result["mash_every"] = mash_every
    result["mash_pulses"] = pulses
    result["overlay"] = OVERLAY_PATH
    result["cpu_accel"] = list(race.cpu_accel)
    result["cpu_vmax"] = list(race.cpu_vmax)
    result["cpu_add"] = list(race.cpu_add)
    result["cpu_step"] = list(race.cpu_step)
    result["goal_tbl"] = list(race.goal_tbl)
    result["rules"] = "ninin_run"
    result["note"] = (
        "three-legged run uses dump TAIIKU physics; pad masks 0x5 and 0xA "
        "match the alternating steps"
    )
    if not race.finished:
        result["note"] = "three-legged run reached the host frame cap before the dump finish check"
    return result


def tama_vmax(sports: int, flags: int = 0, mode: int = 0) -> int:
    bits = flags & 0xF
    if (bits & 1) == 0 and (bits & 2):
        sports = sports >> 1
    cuts = (400, 300, 200, 100) if mode == 2 else (160, 100, 75, 50)
    caps = (0x18000, 0x16000, 0x14000, 0x12000, 0x10000)
    for cut, cap in zip(cuts, caps):
        if sports >= cut:
            return cap
    return caps[-1]


def load_rsin_table(image: disc.DiscImage) -> list[int]:
    ram = exe.load_exe(EXE_PATH, image.read_file(EXE_PATH)).ram
    offset = TAMA_RSIN - 0x80000000
    return [struct.unpack_from("<h", ram, offset + index * 2)[0] for index in range(1025)]


def tama_rsin_raw(table: list[int], angle: int) -> int:
    angle &= 0xFFF
    if angle < 0x401:
        return table[angle]
    if angle < 0x801:
        return table[0x800 - angle]
    if angle < 0xC01:
        return -table[angle - 0x800]
    return -table[0x1000 - angle]


def tama_rsin(table: list[int], angle: int) -> int:
    if angle < 0:
        return -tama_rsin_raw(table, (-angle) & 0xFFF)
    return tama_rsin_raw(table, angle)


def tama_rcos(table: list[int], angle: int) -> int:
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


def tama_abs(value: int) -> int:
    return -value if value < 0 else value


def tama_clamp_word(value: int) -> int:
    if value < 0:
        return 0
    if value >= 0x10001:
        return 0x10000
    return value


def tama_clamp_signed(value: int) -> int:
    if value < -0x10000:
        return -0x10000
    if value >= 0x10001:
        return 0x10000
    return value


def tama_side(rail: int, player_x: int, player_y: int, ball_x: int, ball_y: int) -> int:
    if rail:
        return 7
    if player_x < 49 and player_x >= ball_x + 16:
        if not (ball_y + 80 < player_y) and not (player_y < ball_y - 80):
            return 1
    if player_x < ball_x + 16 and ball_y + 80 < player_y:
        return 2
    if player_x < ball_x + 16 and player_y < ball_y - 80:
        return 3
    if player_x >= ball_x + 16 and player_y < ball_y - 80:
        return 5
    if player_x >= ball_x + 16 and ball_y + 80 < player_y:
        return 6
    return 0


class TamaRace:
    def __init__(
        self,
        overlay: bytes,
        table: list[int],
        sports: int = NEW_GAME_SPORTS,
        flags: int = 0,
    ) -> None:
        self.overlay = overlay
        self.table = table
        self.sports = sports
        self.vmax = tama_vmax(sports, flags)
        self.speed = 0
        self.pos = 0
        self.dist = 0
        self.lat = 0
        self.fwd = 0
        self.lat_in = 0
        self.fwd_in = 0
        self.lat_force = 0
        self.fwd_force = 0
        self.ball_lat = 0
        self.ball_fwd = 0x00800000
        self.ball_y = 0
        self.ball_x = 256
        self.mash_timer = 0
        self.force_timer = 0
        self.speed_timer = 0
        self.rail = 0
        self.side = 1
        self.player_y = 32
        self.player_x = 48
        self.sprite_y = 32 << 16
        self.sprite_x = 48 << 16
        self.frames = 0
        self.finished = False
        self.world = 0
        self.hits = 0

    @property
    def y(self) -> int:
        return high_half(self.dist)

    def close_enough(self) -> bool:
        first = tama_abs((self.ball_y >> 3) - self.player_y)
        second = tama_abs((self.ball_x >> 3) - self.player_x)
        if self.side != 1:
            return False
        return (second + (first >> 2)) <= 32

    def mash(self, trig: int) -> None:
        if self.rail:
            self.lat_in = 0
            self.fwd_in = 0
            return
        if self.close_enough() and (trig & PAD_ACTION):
            self.hits += 1
            if self.fwd_force < 0:
                self.fwd_force = 0
            angle = -((((self.ball_y >> 3) - self.player_y) << 10) >> 6)
            if self.world % 3:
                angle -= 512
            sine = tama_rsin(self.table, angle)
            cosine = tama_rcos(self.table, angle)
            self.lat = (-sine * 0x10000) >> 12
            self.fwd = (cosine * 0x10000) >> 12
            self.mash_timer = 0
        elif self.mash_timer >= 11:
            self.mash_timer = 0
            self.fwd -= 0x4000
            if self.lat_force > 0:
                self.lat -= 0x4000
            elif self.lat_force < 0:
                self.lat += 0x4000
            else:
                self.lat = 0
                self.fwd = 0
        if self.rail == 0:
            self.lat_in = self.lat
            self.fwd_in = self.fwd

    def force_update(self) -> None:
        if self.rail:
            return
        if self.force_timer < 11:
            return
        self.force_timer = 0
        value = tama_clamp_word(self.fwd_force + self.fwd_in)
        power = self.lat_force
        if power > 0:
            mixed = power + self.lat_in
            if mixed <= 0:
                self.lat = 0
                self.lat_in = 0
                self.lat_force = 0
                self.fwd_force = value
                return
        elif power < 0:
            mixed = power + self.lat_in
            if mixed >= 0:
                self.lat = 0
                self.lat_in = 0
                self.lat_force = 0
                self.fwd_force = value
                return
        else:
            mixed = self.lat_in
        self.lat_force = tama_clamp_signed(mixed)
        self.fwd_force = tama_clamp_word(value)

    def integrate(self) -> None:
        if self.fwd_in <= 0:
            self.ball_fwd += 0x18000
        else:
            self.ball_fwd -= 0x18000
        self.ball_lat += self.lat_force
        lat = high_half(self.ball_lat)
        if lat >= 97:
            self.rail = 1
            self.ball_lat = with_high_half(self.ball_lat, 96)
        elif lat < -96:
            self.rail = 2
            self.ball_lat = with_high_half(self.ball_lat, -96)
        if high_half(self.ball_fwd) < 0:
            self.ball_fwd = with_high_half(self.ball_fwd, 0)
        if high_half(self.ball_fwd) >= 128:
            self.ball_fwd = with_high_half(self.ball_fwd, 128)
        self.ball_y = high_half(self.ball_lat << 2)
        self.ball_x = high_half(self.ball_fwd << 1)

    def move(self, held: int) -> None:
        mask = held & 0xF000
        dy = dx = 0
        if mask == PAD_LEFT:
            dx = -0x20000
        elif mask == PAD_RIGHT:
            dx = 0x20000
        elif mask == PAD_UP:
            dy = -0x24000
        elif mask == PAD_DOWN:
            dy = 0x24000
        elif mask == (PAD_LEFT | PAD_DOWN):
            dy, dx = 0x22000, -0x1E000
        elif mask == (PAD_DOWN | PAD_RIGHT):
            dy, dx = 0x22000, 0x1E000
        elif mask == (PAD_UP | PAD_LEFT):
            dy, dx = -0x22000, -0x1E000
        elif mask == (PAD_UP | PAD_RIGHT):
            dy, dx = -0x22000, 0x1E000
        self.sprite_y += dy
        self.sprite_x += dx
        y = high_half(self.sprite_y)
        x = high_half(self.sprite_x)
        if y >= 144:
            y = 144
        if y < -159:
            y = -160
        if x >= 104:
            x = 104
        if x < -103:
            x = -104
        self.player_y = y
        self.player_x = x
        if self.player_y >= 161:
            self.player_y = 160
        if self.player_y < -160:
            self.player_y = -160
        if self.player_x >= 49:
            self.player_x = 48
        if self.player_x < -24:
            self.player_x = -24
        self.sprite_y = with_high_half(self.sprite_y, self.player_y)
        self.sprite_x = with_high_half(self.sprite_x, self.player_x)
        follow = (self.ball_x >> 3) + 16
        if self.player_x < follow:
            self.player_x = follow
            self.sprite_x = with_high_half(self.sprite_x, follow)
        self.side = tama_side(
            self.rail,
            self.player_x,
            self.player_y,
            self.ball_x >> 3,
            self.ball_y >> 3,
        )

    def world_step(self) -> None:
        dist_high = high_half(self.dist)
        if self.world in (0, 3, 6):
            halved = high_half(self.dist >> 1)
            if self.world == 6 and halved >= 256:
                self.fwd_in = 0
                self.speed = 0
                self.world = 0
                self.finished = True
                return
            if halved - 256 >= 256:
                self.dist = with_high_half(self.dist, dist_high - 512)
                self.world += 1
            return
        camera = ((-dist_high) << 2) + 2048
        if self.world in (1, 4) and camera < -1023:
            self.world += 1
            return
        if self.world in (2, 5) and camera < -2047:
            self.dist = 0
            self.world += 1

    def speed_step(self) -> None:
        if self.speed_timer >= 11:
            if self.fwd_in > 0:
                self.speed += 0x2000
            else:
                if self.speed >= 0x10001:
                    self.speed -= 0x4000
                else:
                    self.speed -= 0x1800
                if self.speed >= 0xE001 and self.fwd <= 0xE000:
                    self.speed -= 0x4000
                    if self.speed < 0xE000:
                        self.speed = 0xE000
            if self.speed > self.vmax:
                self.speed = self.vmax
            if self.speed < 0:
                self.speed = 0
            self.speed_timer = 0
        self.pos -= self.speed
        if high_half(self.pos) < 0:
            self.pos = with_high_half(self.pos, 128)
        self.dist += self.speed

    def tick(self, held: int = 0, trig: int = 0) -> dict:
        if self.finished or self.rail:
            return self.snapshot()
        self.frames += 1
        self.mash_timer = (self.mash_timer + 1) & 0xFFFF
        self.force_timer = (self.force_timer + 1) & 0xFFFF
        self.speed_timer = (self.speed_timer + 1) & 0xFFFF
        self.mash(trig)
        self.force_update()
        self.integrate()
        self.move(held)
        self.world_step()
        self.speed_step()
        return self.snapshot()

    def snapshot(self) -> dict:
        rank = [1] if self.finished else []
        return {
            "frames": self.frames,
            "finished": self.finished,
            "sports": self.sports,
            "vmax": self.vmax,
            "player_y": self.player_y,
            "player_x": self.player_x,
            "ball_y": self.ball_y,
            "ball_x": self.ball_x,
            "scroll": high_half(self.dist),
            "world": self.world,
            "rail": self.rail,
            "side": self.side,
            "hits": self.hits,
            "speed": self.speed,
            "rank": rank,
            "finish_x": 512,
        }


def tama_auto_pad(race: TamaRace) -> tuple[int, int]:
    held = 0
    ball_y = race.ball_y >> 3
    ball_x = (race.ball_x >> 3) + 16
    best = ball_y
    best_score = None
    for player_y in range(ball_y - 40, ball_y + 41):
        angle = -(((ball_y - player_y) << 10) >> 6)
        if race.world % 3:
            angle -= 512
        sine = tama_rsin(race.table, angle)
        cosine = tama_rcos(race.table, angle)
        lateral = (-sine * 0x10000) >> 12
        forward = (cosine * 0x10000) >> 12
        if forward <= 0:
            continue
        score = (
            forward
            - abs(race.lat_force + lateral) * 3
            - abs(race.ball_y) * 2
            - abs(player_y - ball_y)
        )
        if best_score is None or score > best_score:
            best_score = score
            best = player_y
    if race.player_x > ball_x + 1:
        held |= PAD_LEFT
    elif race.player_x < ball_x - 1:
        held |= PAD_RIGHT
    if race.player_y > best + 1:
        held |= PAD_UP
    elif race.player_y < best - 1:
        held |= PAD_DOWN
    trig = PAD_ACTION if race.close_enough() else 0
    return held, trig


def run_tama(
    image: disc.DiscImage,
    sports: int = NEW_GAME_SPORTS,
    mash_every: int = 8,
    max_frames: int = MAX_FRAMES,
    auto: bool = True,
) -> dict:
    overlay = load_overlay(image)
    race = TamaRace(overlay, load_rsin_table(image), sports)
    pulses = 0
    while not race.finished and race.rail == 0 and race.frames < max_frames:
        held = 0
        trig = 0
        if auto:
            held, trig = tama_auto_pad(race)
        elif mash_every > 0 and race.frames % mash_every == 0:
            trig = PAD_ACTION
        if trig:
            pulses += 1
        race.tick(held, trig)
    result = race.snapshot()
    result["mash_every"] = mash_every
    result["mash_pulses"] = pulses
    result["overlay"] = OVERLAY_PATH
    result["rules"] = "tama_run"
    result["note"] = (
        "ball-roll uses dump TAIIKU physics; d-pad mask 0xF000 walks sprite 96 "
        "and pad trigger 0x20 mashes when the player is close"
    )
    if race.rail:
        result["note"] = "ball-roll hit a dump side rail before the finish check"
    elif not race.finished:
        result["note"] = "ball-roll reached the host frame cap before the dump finish check"
    return result


