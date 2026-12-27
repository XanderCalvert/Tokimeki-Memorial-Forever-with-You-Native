"""Rev 4 sports-day scavenger and spoon runs from TAIIKU.EXN.

Confirmed on the local Rev 4 dump: overlays load at 0x80132000.
`TAIIKU.EXN` reads sports-day text through 0x8018F000, reads the sports
stat at 0x800E625E, and runs the scavenger mash loop with pad trigger
bit 0x20. Signed 0x8015 offsets place the runner table at 0x80149508
and the CPU accel, speed, and finish tables in overlay data.
Spoon relay loads `SPOON.BIN` from LBA `0xB8B7`, uses the same sports
gain table, pad trigger `0x20`, and finish scroll 1921, and steers with
held-pad masks `0x5` and `0xA`. The borrow-and-walk stretch before the
scavenger run is not Confirmed in this host slice.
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

import disc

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


def run_scavenger(
    image: disc.DiscImage,
    sports: int = NEW_GAME_SPORTS,
    mash_every: int = 8,
    max_frames: int = MAX_FRAMES,
) -> dict:
    overlay = load_overlay(image)
    race = KariRace(overlay, sports)
    held = 0
    while not race.finished and race.frames < max_frames:
        pad = 0
        if mash_every > 0 and race.frames % mash_every == 0:
            pad = PAD_ACTION
            held += 1
        race.tick(pad)
    result = race.snapshot()
    result["mash_every"] = mash_every
    result["mash_pulses"] = held
    result["overlay"] = OVERLAY_PATH
    result["cpu_accel"] = list(race.cpu_accel)
    result["cpu_vmax"] = list(race.cpu_vmax)
    result["cpu_thresh"] = list(race.cpu_thresh)
    result["goal_tbl"] = list(race.goal_tbl)
    result["rules"] = "scavenger_run"
    result["note"] = (
        "scavenger run uses dump TAIIKU physics; borrow-and-walk before the run "
        "is not Confirmed in this slice"
    )
    if not race.finished:
        result["note"] = "scavenger run reached the host frame cap before the dump finish check"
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
