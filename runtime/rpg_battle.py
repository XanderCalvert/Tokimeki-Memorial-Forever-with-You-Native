"""Rev 4 RPG battles from RPG_BAT.EXN.

Confirmed on the local Rev 4 dump: `0x8014E780` maps the battle argument
at `0x80122BB0` to a snake, deer, bear, delinquents, delinquents followed
by the boss, a robot, or an alien. `0x80144010` sets HP from condition and
picks the club skill from the club records at `0x800E67BC`. Player, enemy,
and partner act on frame timers. `0x801495DC` and `0x80148F70` roll the
player's damage; `0x80144C84` and `0x801447E0` roll the enemy's.
`DATE.EXN` `0x8013CBF4` and `SHUGAKU.EXN` `0x80135DB8` pay out the result.
"""
from __future__ import annotations

import festival

OVERLAY_PATH = "/CDROM/EXEDIR/RPG_BAT.EXN"
INIT_CALL = 0x8013B6D4
INIT_JAL = 0x0C0539E0  # jal 0x8014E780

SNAKE, DEER, BEAR = 0x10000, 0x20000, 0x40000
GANG, BOSS, RAGE = 0x100000, 0x200000, 0x400000
ROBOT, ALIEN = 0x8000000, 0x80000000
MODES = {1: SNAKE, 2: DEER, 3: BEAR, 4: GANG, 5: GANG, 6: ROBOT, 7: ALIEN}
NAMES = {1: "snake", 2: "deer", 3: "bear", 4: "delinquents", 5: "boss", 6: "robot", 7: "alien"}
ENEMY_NAMES = {
    SNAKE: 0x8015D89C, DEER: 0x8015D8B4, BEAR: 0x8015D8CC, GANG: 0x8015D8E4,
    BOSS: 0x8015D8DC, RAGE: 0x8015D8DC, ROBOT: 0x8015D90C, ALIEN: 0x8015D8EC,
}
OPENINGS = {SNAKE: 0x8015D920, DEER: 0x8015D93C, BEAR: 0x8015D958, GANG: 0x8015D974}
INF = 0x7FFFFFFF

PARTNER_HP = {
    0: 256, 1: 99, 2: 312, 3: 304, 4: 189, 5: 298, 6: 1878,
    7: 277, 8: 365, 9: 173, 10: 265, 13: 573, 14: INF,
}
PARTNER_WAIT = {
    0: 200, 1: 10, 2: 300, 3: 300, 4: 300, 5: 300, 6: 260,
    7: 240, 8: 260, 9: 260, 10: 260, 13: 170, 14: INF,
}
HIDDEN = 0x40000000
WAITING = 0x80000000
CHARGING = 0x10001000
FIRING = 0x10001001
CHARGE = 10801

ATTACK, DEFEND, SKILL = 0x01000000, 0x02000000, 0x04000000
COMMANDS = (("Attack", ATTACK), ("Defend", DEFEND), ("Skill", SKILL))
MENU = 0x10000
GUARD = 0x100
LOCKED = 0x1000

DIGITS = 0x8015CDA4
SKILL_NAMES = (
    0x8015B010, 0x8015D174, 0x8015C2A0, 0x8015BA80, 0x8015DA80, 0x8015AD90,
    0x8015E480, 0x8015CB30, 0x8015DB20, 0x8015CD40, 0x8015A9E0, 0x8015CC70,
)
GROUP_SKILLS = (1, 2, 5, 6)
JOKES = 0x8015EEF0
COMEDY = {
    0: (0x8015AD30, 0x8015AD40), 1: (0x8015BD80,), 2: (0x8015AFA0,),
    3: (0x8015BBE0, 0x8015BBF0), 4: (0x8015CA80,), 5: (0x8015C420,),
    7: (0x8015BA40,), 8: (0x8015A9A0,), 9: (0x8015C558, 0x8015C570), 10: (0x8015CC30,),
}
PUNCHES = {2: 0x8015B52C, 3: 0x8015B454, 4: 0x8015B490, 5: 0x8015B580, 6: 0x8015B5D4}
ALLIES = (0x8015B4CC, 0x8015B4EC, 0x8015B50C)
BOSS_TALK = {
    1: (230, (0x8015E000, 0x8015E01C)), 2: (180, (0x8015DFE4,)),
    3: (150, (0x8015DFCC,)), 4: (180, (0x8015DFB8,)),
    5: (200, (0x8015DF98,)), 6: (200, (0x8015DF98,)),
}
LOOT = {SNAKE: 0x8015EFA0, DEER: 0x8015EFB0, BEAR: 0x8015EFC0}
RESCUES = {
    SNAKE: (
        0x8015C5F0,
        ((120, ("p", 0x8015C614)), (90, (0x8015C634,)), (90, ("p", 0x8015C648)),
         (90, (0x8015C65C, 0x8015C674))),
        (0x8015C69C, 0x8015C6B0, 0x8015C6D0, 0x8015C6E8),
    ),
    DEER: (
        0x8015C828,
        ((120, ("p", 0x8015C850)), (200, (0x8015C790,)), (60, ("p", 0x8015C86C)),
         (90, (0x8015C874,)), (160, (0x8015C7B0, 0x8015C7C8)), (90, (0x8015C888,)),
         (120, (0x8015C8AC,)), (200, (0x8015C7DC, 0x8015C7F8, 0x8015C810))),
        (0x8015C8CC, 0x8015C8E0, 0x8015C8FC, 0x8015C914),
    ),
    BEAR: (
        0x8015AA98,
        ((120, ("p", 0x8015AABC, 0x8015AADC)), (120, (0x8015AAF0, 0x8015AB04, 0x8015AB1C)),
         (170, (0x8015AA60, 0x8015AA88))),
        (0x8015AB38, 0x8015AB4C, 0x8015AB6C, 0x8015AB88),
    ),
}


def div(a: int, b: int) -> int:
    return a // b if a >= 0 else -(-a // b)


def club_skill(records: list[dict]) -> int:
    """`0x80144010`: the last club record whose bits 25-26 are 3."""
    skill = 255
    for club, record in enumerate(records[:12]):
        if record.get("mastered"):
            skill = club
    if skill == 11 and any(record["strength"] for record in records[:12]):
        return 255
    return skill


class Unit:
    def __init__(self, hp: int = 0, flag: int = 0):
        self.hp = self.hp_max = hp
        self.flag = flag
        self.timer = 0
        self.count = 0
        self.seq = None

    @property
    def busy(self) -> bool:
        return bool(self.flag & 0xFF)


class Battle:
    title = "RPG battle"
    controls = "Up and Down choose a command. C or Space confirms. X skips a message."
    width, height = 320, 240

    def __init__(self, ctx: festival.Context, records: list[dict] | None = None):
        self.ctx = ctx
        self.overlay = festival.load_overlay(ctx.image, "RPG_BAT")
        if self.overlay.u32(INIT_CALL) != INIT_JAL:
            raise festival.FestivalError("RPG battle is missing from RPG_BAT.EXN")
        self.battle = 4 if ctx.choice is None else ctx.choice
        if self.battle not in MODES:
            raise festival.FestivalError("--choice must be a battle from 1 to 7")
        self.caller = ctx.partner
        if self.caller not in PARTNER_HP:
            raise festival.FestivalError("--partner must be 0 to 10, 13, or 14")
        if ctx.event is not None and not 0 <= ctx.event < 12:
            raise festival.FestivalError("--event must be a club skill from 0 to 11")
        if records is None:
            records = [{"strength": 0, "mastered": club == ctx.event} for club in range(12)]
            if self.battle == 5 and ctx.event is None:
                records[11]["mastered"] = True
        self.mode = MODES[self.battle]
        self.variant = self.battle == 5
        self.skill = club_skill(records)
        self.strength = records[self.skill]["strength"] if self.skill != 255 else 0
        self.has_skill = self.skill != 255 and not self.mode & 0x800F0000
        self.ready = self.has_skill
        self.gauge = 100 if self.skill != 255 else 0
        self.hits = 0

        girl = self.caller
        if self.mode & 0xF0000:
            girl = girl if girl == 13 else 14
        elif girl in (13, 14):
            girl = 9
        if self.mode == ALIEN:
            girl = 2
        if self.mode == ROBOT:
            girl = 14
        self.girl = girl
        condition = ctx.stat("condition")
        self.player = Unit(condition * 10 if condition else 10)
        if self.mode == ROBOT:
            self.player.flag = LOCKED
        else:
            self.player.timer = 0xFFFF
        self.partner = Unit(PARTNER_HP[girl])
        self.rate = 0
        self.gang = [0, 0, 0]
        if self.mode & 0xF0000:
            self.enemy = Unit(1, self.mode)
        elif self.mode == ROBOT:
            self.enemy = Unit(5000, ROBOT | 2)
        elif self.mode == ALIEN:
            self.enemy = Unit(INF, ALIEN)
            self.rate = 1000
        else:
            self.enemy = Unit(0x10000, GANG)
            self.rate = 1000 if self.variant else 1500
            self.gang = [5000 if self.variant else 9999] * 3
        self.ending = Unit()
        self.charmed = [0, 0, 0]
        self.weights = [0, 0, 0, 0]
        self.miss_weight = 0
        self.delay = 0
        self.judge_weights = [0, 0]
        self.target = 0
        self.damage = [0, 0, 0]
        self.outcome = 0
        self.finished = False
        self.held = self.pressed = 0
        self.cursor = 0
        self.frame = 0
        self.turns = 0
        self.msg: list[str] = []
        self.msg_index = 0
        self.msg_time = 0
        self.msg_count = 0
        self.cache: dict[int, dict] = {}
        self.surname = ctx.profile["surname"]
        self.intro = self.opening()

    # Text

    def fragment(self, address: int) -> dict:
        if address not in self.cache:
            self.cache[address] = festival.resolve(self.overlay, address, self.ctx.dictionary)
        return self.cache[address]

    def text(self, address: int) -> str:
        return self.fragment(address)["text"]

    def number(self, value: int) -> str:
        return "".join(self.text(DIGITS + int(d) * 4) for d in str(max(0, value)))

    def line(self, *parts) -> dict:
        """Join dump fragments with the player name, partner name, and a number."""
        inserts = {"p": self.surname, "G": self.ctx.girl_surname(self.girl), "n": ""}
        for part in parts:
            if isinstance(part, tuple):
                inserts["n"] = self.number(part[0])
        pieces = [self.fragment(p) for p in parts if isinstance(p, int)]
        used = {key for key in inserts for piece in pieces
                if not piece["fallback"] and "{" + key + "}" in piece["text"]}
        out = []
        for part in parts:
            if isinstance(part, int):
                text = self.text(part)
                for key in used:
                    text = text.replace("{" + key + "}", inserts[key])
                out.append(text)
            else:
                key = "n" if isinstance(part, tuple) else part
                if key not in used:
                    out.append(inserts[key])
        record = dict(pieces[0])
        record["text"] = "".join(out)
        if len(pieces) > 1:
            record["parts"] = [piece["id"] for piece in pieces]
        return record

    def show(self, lines: list, time: int) -> None:
        records = [self.line(item) if isinstance(item, int) else item for item in lines]
        self.ctx.lines.extend(records)
        self.msg = [record["text"] for record in records]
        self.msg_index = 0
        self.msg_time = time
        self.msg_count = 0

    @property
    def talking(self) -> bool:
        return self.msg_index < len(self.msg)

    def step_message(self) -> None:
        if not self.talking:
            return
        self.msg_count += 1
        if self.pressed & festival.PAD_CROSS and self.msg_count >= 3:
            self.msg_count = self.msg_time + 1
        if self.msg_count > self.msg_time:
            self.msg_index += 1
            self.msg_count = 0

    def gate(self, index: int = 0):
        while self.talking and (not index or self.msg_index < index):
            yield

    def say(self, time: int, *lines):
        self.show(list(lines), time)
        yield from self.gate()

    def named(self, address: int) -> dict:
        return self.line("p", address)

    def amount(self, head, middle: int, value: int, tail: int) -> dict:
        return self.line(head, middle, (value,), tail)

    def wait(self, frames: int, guard: bool = False):
        for _ in range(frames):
            if guard and self.player.flag == DEFEND:
                self.player.flag = GUARD
            yield

    def scene(self, steps) -> object:
        for time, items in steps:
            if items[0] == "p":
                yield from self.say(time, self.named(items[1]), *items[2:])
            else:
                yield from self.say(time, *items)

    def loot(self, prefix: int, table: int, weighted: bool) -> list[dict]:
        picks = 3 if self.mod(5) == 0 else 2
        found = set()
        for _ in range(picks):
            if weighted:
                found.add((0, 0, 0, 0, 1, 1, 1, 2, 2, 3)[self.mod(10)])
            else:
                found.add(self.mod(4))
        return [self.line(prefix, self.overlay.u32(table + i * 4)) for i in sorted(found)]

    # Rolls

    def mod(self, n: int) -> int:
        return self.ctx.rand() % (abs(n) or 1)

    def roll(self, a: int, b: int) -> int:
        return self.mod(a) + self.mod(b)

    @property
    def kind(self) -> int:
        return self.enemy.flag & 0xFFFF0000

    @property
    def guarding(self) -> bool:
        return bool(self.player.flag & GUARD)

    def pick_target(self) -> None:
        kind = self.kind
        if kind == GANG:
            r = self.mod(15 if self.player.flag & 1 else 4)
            self.target = r + 1 if r < 2 else 0
        else:
            self.target = {SNAKE: 16, DEER: 17, BEAR: 18, BOSS: 3, RAGE: 3, ROBOT: 4, ALIEN: 5}[kind]

    def attack_roll(self) -> None:
        sports = min(self.ctx.stat("sports"), 300)
        base = self.roll(100, 100) + sports * 9 // 2
        r = self.mod(4096)
        if r == 0:
            value = 9999
        elif r < 64:
            value = 0
        elif r < 270:
            value = self.roll(500, 1000) + base
        else:
            value = base
        self.damage[0] = min(value, 9999)
        if self.kind & (BOSS | RAGE) and not self.has_skill and value:
            self.enemy.hp -= 1500

    def skill_roll(self) -> None:
        base = max(50, min(550, self.strength)) * 10 - 500
        gang = self.kind == GANG
        roll, mod, d = self.roll, self.mod, self.damage
        s = self.skill
        if s == 2:
            if gang:
                d[:] = [roll(2500, 2500) + 2500 for _ in range(3)]
                d[self.target] = 9999
            else:
                d[0] = 9999
        elif s == 5:
            if gang:
                d[:] = [roll(2500, 1000) + 2000 for _ in range(3)]
                d[self.target] += 2000
            else:
                d[0] = roll(2500, 1000) + 4000
        elif s == 6:
            if gang:
                d[:] = [mod(50) * 100 + 2000, mod(50) * 100 + 1000, mod(50) * 100 + 1000]
            else:
                d[0] = mod(50) * 100 + 3000
        elif s == 1:
            for i in range(3 if gang else 1):
                d[i] = roll(6000, base)
        elif s == 4:
            d[0] = 1000 if gang and mod(100) < 20 else roll(base // 2, 3500) + 2500
        elif s == 0:
            d[0] = mod(base // 1000 + 1) * 1000 + 5000
        elif s == 9:
            d[0] = roll(base // 2, base // 2) + 6000
        elif s == 3:
            d[0] = roll(1500, base) + 3000
        elif s == 7:
            d[0] = roll(base, base + 2000) + 1000
        elif s == 10:
            d[0] = roll(base, base + 1000) + 2000
        elif s == 8:
            d[0] = roll((base + 2000) // 2, (base + 2000) // 2) + 4000
        elif s == 11:
            level = min(self.hits // 2, 4) if self.hits < 16 else 5
            self.hits = level
            if level < 5:
                d[0] = roll(500 * (level + 1), 500 * (level + 1))
            else:
                if not gang:
                    self.enemy.hp -= 30000
                d[0] = 9999

    def roll_damage(self) -> None:
        if self.mode & (0xF0000 | ALIEN):
            self.attack_roll()
        else:
            if self.player.flag & 2:
                self.skill_roll()
            else:
                self.attack_roll()
        self.damage = [min(v, 9999) for v in self.damage]

    def enemy_roll(self) -> None:
        guts = min(self.ctx.stat("guts"), 150)
        p = self.player
        action = self.enemy.flag & 0xFFFF
        if self.mode == ALIEN:
            if action == 2:
                v = self.roll(p.hp_max // 10, p.hp_max // 10) + 150
            else:
                v = self.roll(p.hp_max // 10, p.hp_max * 5 // 100) + 100
            v = self.rate * (v * (225 - guts) // 150) // 1000
            if self.guarding:
                self.rate += 100
                v //= 2
        elif self.mode == GANG:
            if action == 4:
                v = self.mod(p.hp_max * 50 // 100 - 1000) + 1000
                v = v // 10 if self.guarding else v
            else:
                v = self.mod(p.hp_max * 25 // 100 - 500) + 500
                v = v // 3 if self.guarding else v
            v = self.rate * (v * (225 - guts) // 150) // 1000
        elif self.mode & 0xF0000:
            v = p.hp // (100 if self.guarding else 10)
        elif p.flag & LOCKED:
            v = p.hp // 2
        else:
            v = 0 if p.hp < 20 else p.hp // (50 if self.guarding else 5)
        self.damage[0] = v

    def hurt(self, target: int, value: int, heal: bool = False) -> None:
        if target < 3:
            self.charmed[target] = 0
            self.gang[target] = max(0, self.gang[target] - value)
        elif target <= 5:
            self.enemy.hp = max(0, self.enemy.hp - value)
        elif target in (32, 33):
            p = self.player
            p.hp = min(p.hp_max, p.hp + value) if heal else max(0, p.hp - value)

    def hurt_group(self) -> None:
        if self.kind == GANG:
            for i in range(3):
                self.hurt(i, self.damage[i])
        else:
            self.hurt(self.target, self.damage[0])

    # Frame

    def idle(self) -> bool:
        return not (self.player.busy or self.enemy.busy or self.partner.busy or self.ending.busy)

    def run_seq(self, unit: Unit, make) -> None:
        if unit.seq is None:
            unit.seq = make()
        seq = unit.seq
        try:
            next(seq)
        except StopIteration:
            if unit.seq is seq:
                unit.seq = None

    def tick(self, pad: int) -> None:
        if self.finished:
            return
        self.frame += 1
        self.pressed = pad & ~self.held
        self.held = pad
        if self.intro is not None:
            try:
                next(self.intro)
            except StopIteration:
                self.intro = None
            self.step_message()
            return
        p, e, g = self.player, self.enemy, self.partner
        if not p.flag & 0xFF0111FF:
            p.timer += 1
        if not (e.busy or p.busy or g.busy):
            if not e.flag & LOCKED:
                e.timer += 1
            if not g.flag & (LOCKED | WAITING):
                g.timer += 1
        self.partner_step()
        if self.finished:
            return
        self.check_win()
        self.player_step()
        self.check_win()
        self.enemy_step()
        self.check_win()
        if self.ending.flag == 1 and not self.finished:
            self.run_seq(self.ending, self.victory)
        self.step_message()

    def opening(self):
        if self.mode == ALIEN:
            yield from self.say(90, 0x8015D98C)
            yield from self.say(150, 0x8015D9A4, 0x8015D9C0)
            self.partner.flag = CHARGING
        elif self.mode in OPENINGS:
            yield from self.say(90, OPENINGS[self.mode])

    def end(self, outcome: int) -> None:
        self.outcome = outcome
        self.finished = True
        self.msg = []
        girls = self.ctx.girls

        def add(girl: int, field: str, value: int) -> None:
            girls[girl][field] = max(0, min(128, girls[girl][field] + value))

        if self.battle in (4, 5):
            if outcome:
                self.ctx.add_stat("stress", 5)
            elif self.battle == 5:
                for girl in range(11):
                    if self.ctx.eligible(girl):
                        add(girl, "field_1be", 3)
                    if girl == self.caller:
                        add(girl, "field_1be", 2)
            elif self.caller < len(girls):
                add(self.caller, "field_1be", 2)
        elif self.battle == 7 and self.caller < len(girls):
            if outcome:
                add(self.caller, "field_1c2", 1)
            else:
                add(self.caller, "field_1be", 1)
                add(self.caller, "field_1c2", 2)

    # Player

    def commands(self) -> tuple:
        return COMMANDS if self.ready else COMMANDS[:2]

    def menu(self) -> None:
        p = self.player
        if not p.flag & MENU:
            return
        options = self.commands()
        self.cursor = min(self.cursor, len(options) - 1)
        if self.pressed & festival.PAD_UP:
            self.cursor = (self.cursor - 1) % len(options)
        elif self.pressed & festival.PAD_DOWN:
            self.cursor = (self.cursor + 1) % len(options)
        if self.pressed & festival.PAD_CIRCLE:
            p.flag = (p.flag ^ options[self.cursor][1]) & ~MENU

    def player_step(self) -> None:
        p = self.player
        self.menu()
        if p.timer > 120:
            p.flag |= MENU
            p.timer = 0
            self.cursor = 0
        command = p.flag & 0xFF000000
        if command and self.idle():
            self.turns += 1
            if command == ATTACK:
                p.flag = 1
                if self.mode == ALIEN:
                    self.partner.count += 600
                self.gauge += self.mod(15) + 30
            elif command == DEFEND:
                p.flag = GUARD
                self.gauge += self.mod(15) + 20
            elif command == SKILL:
                p.flag = 2
                self.gauge -= 100
                self.ready = False
            self.gauge = min(self.gauge, 170)
            if self.gauge >= 100 and self.has_skill:
                self.ready = True
        state = p.flag & 0x1FF
        if state in (GUARD, 260):
            self.run_seq(p, self.defend)
        elif state == 1:
            self.run_seq(p, self.attack)
        elif state == 2:
            self.run_seq(p, self.use_skill)

    def clear_player(self) -> None:
        self.player.flag = 0
        self.player.timer = 0

    def attack(self):
        self.pick_target()
        self.roll_damage()
        value = self.damage[0]
        first = self.named(0x8015BB28)
        if value == 0:
            second = self.line("p", 0x8015BB28, 0x8015BB30)
        else:
            second = self.amount("p", 0x8015BB3C, value, 0x8015BB40)
        self.show([first, second], 60)
        yield from self.gate(1)
        self.hurt(self.target, value)
        yield from self.gate()
        yield from self.wait(20)
        self.clear_player()

    def defend(self):
        p = self.player
        count = 0
        while True:
            count += 1
            if count >= 151 and not (self.enemy.busy or self.partner.busy):
                break
            yield
        p.flag = 260
        heal = p.hp_max // 20 or 1
        yield from self.say(60, self.named(0x8015BB10))
        self.hurt(33, heal, heal=True)
        yield from self.wait(20)
        self.clear_player()
        p.timer = self.roll(30, 30) + 30 if self.kind == ALIEN else self.roll(40, 30) + 60

    def use_skill(self):
        self.pick_target()
        self.roll_damage()
        yield from self.say(90, SKILL_NAMES[self.skill])
        if self.skill == 1:
            x, y = self.mod(41), self.mod(41)
            if y == x:
                y = (y + 1) % 41
            z = self.mod(41)
            if z == x:
                z = (z + 1) % 41
            if z == y:
                z = (z + 1) % 41
            yield from self.say(90, *(self.overlay.u32(JOKES + i * 4) for i in (x, y, z)))
            if self.mode == ROBOT:
                yield from self.say(90, 0x8015D19C)
                self.hurt(self.target, self.damage[0])
                yield from self.say(150, 0x8015D150)
            else:
                self.hurt_group()
                yield from self.say(120, *self.comedy())
        else:
            if self.skill == 2:
                for address in (0x8015C2C8, 0x8015C2E0, 0x8015C2FC):
                    yield from self.say(60, address)
            if self.skill in GROUP_SKILLS:
                self.hurt_group()
            else:
                self.hurt(self.target, self.damage[0])
        yield from self.wait(40)
        if self.skill == 11:
            self.hits = 0
        self.clear_player()

    def close_to_six(self) -> bool:
        return self.ctx.relation(6) < 2

    def comedy(self) -> tuple:
        if self.girl == 6:
            return (0x8015C1E0 if self.close_to_six() else 0x8015C200,)
        if self.girl == 9 and self.partner.flag == HIDDEN:
            return (0x8015C520, 0x8015C538)
        return COMEDY.get(self.girl, ())

    # Enemy

    def enemy_limit(self) -> int:
        kind = self.kind
        if kind & 0xF0000:
            return 330
        if kind == ROBOT:
            return 360
        return self.delay + 150

    def enemy_step(self) -> None:
        e = self.enemy
        if self.finished:
            return
        if e.timer > self.enemy_limit() and self.idle():
            self.delay = self.roll(20, 40)
            e.timer = 0
            e.flag |= self.enemy_action()
            if not e.busy:
                e.timer = self.roll(60, 90)
        if e.busy:
            self.run_seq(e, self.enemy_seq)

    def take(self, index: int) -> None:
        self.weights[index] -= 5

    def enemy_action(self) -> int:
        kind, w = self.kind, self.weights
        if kind & 0xF0000:
            self.enemy.count += 1
            return 1 if self.enemy.count < 3 else 2
        if kind == ROBOT:
            self.hits += 2
            return 1
        if kind == GANG:
            return self.gang_action()
        if kind == ALIEN:
            if sum(w) < 6:
                w[:] = [15, 5, 10, 10]
            r = self.mod(sum(w))
            for i, action in enumerate((0, 4, 1, 2)):
                if r < sum(w[: i + 1]) or i == 3:
                    self.take(i)
                    return action
        if kind == BOSS and self.enemy.hp < self.enemy.hp_max // 3:
            w[0:3] = [0, 5, 15]
            return 3
        if sum(w[:3]) < 11:
            w[0:3] = [20, 15, 20] if kind == BOSS else [25, 15, 15]
        r = self.mod(sum(w[:3]))
        if r < w[0]:
            self.take(0)
            return 0
        if r < w[0] + w[1]:
            self.take(1)
            return 1
        self.take(2)
        self.hits += 2
        return 2 if kind == BOSS else 4

    def gang_action(self) -> int:
        guts = min(self.ctx.stat("guts"), 150)
        self.target = self.mod(3)
        w = self.weights
        if sum(w) < 21:
            w[:] = [15, 15, 5, 30] if self.variant else [10, 10, 0, 40]
        r = self.mod(self.miss_weight + sum(w))
        if r < w[0]:
            self.take(0)
            return 1
        if r < w[0] + w[1]:
            self.take(1)
            return 0
        charmed = self.charmed[self.target] == 1
        if r < self.miss_weight + w[0] + w[1] + w[2]:
            if charmed:
                self.damage[0] = self.roll(100, 100)
                return 4
            w[2] = max(0, w[2] - 5)
            self.miss_weight = max(0, self.miss_weight - 20)
            return 3
        self.take(3)
        if not self.variant:
            self.rate += 25
        if charmed:
            self.damage[0] = self.roll(100, 100)
            return 4
        if self.partner.flag != HIDDEN and self.mod(100) < 5:
            v = self.partner.hp // 10
            self.damage[0] = v // 10 if self.guarding else v
            self.hits += 2
            return 6
        if self.player.flag != GUARD and self.mod(100) < 5:
            self.damage[0] = self.rate * self.roll(10, 10) // 1000
            self.hits += 1
            return 5
        v = self.rate * (self.roll(125, 75) * (225 - guts) // 150) // 1000
        self.damage[0] = v // 10 if self.guarding else v
        self.hits += 1
        return 2

    def clear_enemy(self) -> None:
        self.enemy.flag = self.kind
        self.enemy.timer = 0

    def enemy_seq(self):
        kind, action = self.kind, self.enemy.flag & 0xFFFF
        if kind & 0xF0000:
            yield from (self.animal_attack() if action == 1 else self.rescue())
        elif kind == GANG:
            if action == 1:
                yield from self.say(200, 0x8015B160, 0x8015B178)
            else:
                yield from self.punch(action)
        elif kind in (BOSS, RAGE):
            yield from self.boss_seq(action)
        elif kind == ROBOT:
            if action == 2:
                yield from self.say(90, self.named(0x8015BF9C))
                yield from self.say(240, 0x8015BEF0)
                self.enemy.flag = ROBOT | 1
            yield from self.robot_attack()
        elif action == 4:
            yield from self.say(90, 0x8015DD20)
            yield from self.wait(20)
        else:
            yield from self.alien_attack(action)
        self.clear_enemy()

    def animal_attack(self):
        self.enemy_roll()
        name = {SNAKE: 0x8015D750, DEER: 0x8015D774, BEAR: 0x8015D798}[self.mode]
        value = self.damage[0]
        self.show([name, self.amount("p", 0x8015D7BC, value, 0x8015D7C0)], 60)
        yield from self.gate(1)
        self.hurt(33, value)
        yield from self.gate()
        yield from self.wait(20)

    def rescue(self):
        attack, steps, result = RESCUES[self.mode]
        yield from self.say(60, attack)
        yield from self.wait(100)
        self.player.hp = max(0, min(self.player.hp, 3))
        self.player.flag = LOCKED
        yield from self.scene(steps)
        yield from self.say(90, *result, *self.loot(0x8015D858, LOOT[self.mode], False))
        self.end(0)

    def punch(self, action: int):
        base = PUNCHES[action]
        p = self.player
        value = self.damage[0]
        lines = [base + self.target * 0x10, base + 0x30]
        target = 33
        if action == 4:
            r = self.mod(2)
            target = (r + 1, r * 2, 1 - r)[self.target]
            ally = ALLIES[target]
            lines.append(self.amount(ally, ally + 8, value, ally + 0xC))
        elif action == 6:
            lines.append(self.line("p", base + 0x3C, "G", base + 0x40))
            lines.append(self.amount("p", base + 0x4C, value, base + 0x50))
        elif action != 3:
            lines.append(self.amount("p", base + 0x3C, value, base + 0x40))
        self.show(lines, 60)
        yield from self.gate(1)
        if action == 5:
            p.flag |= LOCKED
            if p.flag & MENU:
                p.flag &= ~MENU
                p.timer = 0
        if action != 3:
            yield from self.gate(len(lines) - 1)
            self.hurt(target, value)
            if p.hp == 0:
                p.flag = LOCKED
                yield from self.gate()
                yield from self.wait(120)
                yield from self.say(160, 0x8015B194, 0x8015B1B4)
                self.end(1)
                return
        yield from self.gate()
        yield from self.wait(20)
        if action in (2, 6):
            p.flag &= ~LOCKED
        elif action == 5:
            p.flag &= 0x00FFFFFF & ~LOCKED

    def boss_seq(self, action: int):
        p, e = self.player, self.enemy
        if action == 1:
            alt = self.mod(2)
            band = e.hp * 6 // e.hp_max
            if band == 0:
                time, lines = (150, (0x8015E080,)) if alt else (250, (0x8015E034, 0x8015E048, 0x8015E060))
            else:
                time, lines = BOSS_TALK[band]
            yield from self.say(time, *lines)
            yield from self.wait(20)
            return
        if action == 3:
            yield from self.say(220, 0x8015DE60, 0x8015DE7C)
            yield from self.wait(100)
            e.flag = RAGE | 3
            yield from self.wait(20)
            return
        if action == 2:
            if self.mod(10) == 0 and p.flag == 0:
                yield from self.wait(max(1, 120 - p.timer))
                p.flag |= MENU
                p.timer = 0
                yield from self.wait(90)
            yield from self.say(120, 0x8015DE50)
            yield from self.wait(60)
            if p.flag == 0:
                p.flag |= MENU
                p.timer = 0
            yield from self.wait(43)
            yield from self.wait(60, guard=True)
            yield from self.wait(33)
            middle = 0x8015E098
        else:
            self.mod(6)
            yield from self.wait(277)
            if p.flag == DEFEND:
                p.flag = GUARD
            yield from self.wait(19)
            middle = 0x8015E0B0
        self.enemy_roll()
        value = self.damage[0]
        yield from self.say(60, self.amount("p", middle, value, middle + 4))
        self.hurt(33, value)
        if p.hp == 0:
            p.flag = LOCKED
            yield from self.wait(20)
            yield from self.say(280, 0x8015DE94, 0x8015DEB0)
            self.end(1)
            return
        yield from self.wait(20)

    def robot_attack(self):
        self.enemy_roll()
        value = self.damage[0]
        yield from self.say(200, 0x8015BF0C)
        yield from self.wait(60)
        yield from self.say(280, 0x8015BF34)
        yield from self.say(170, 0x8015BF5C)
        self.hurt(33, value)
        yield from self.wait(50)
        if self.player.flag & LOCKED:
            self.player.flag &= ~LOCKED
            self.player.timer = 0xFFFF

    def alien_attack(self, action: int):
        p = self.player
        base = 0x8015DD44 if action == 1 else 0x8015DD74
        if p.flag == DEFEND:
            p.flag = GUARD
        p.flag |= LOCKED
        self.show([base], 60)
        while self.talking:
            yield from self.wait(1, guard=True)
        p.flag &= ~LOCKED
        yield from self.wait(76 if action == 1 else 260, guard=True)
        self.enemy_roll()
        value = min(self.damage[0], p.hp - 1)
        middle = base + (0x18 if action == 1 else 0x1C)
        self.show([self.amount("p", middle, value, middle + 4)], 60)
        self.hurt(33, value)
        if p.hp == 1:
            p.flag = LOCKED
            self.partner.flag = 0
            yield from self.gate()
            yield from self.wait(120)
            yield from self.say(90, self.named(0x8015DDA8))
            yield from self.wait(60)
            self.end(1)
            return
        yield from self.gate()
        yield from self.wait(20)

    # Victory

    def check_win(self) -> None:
        if self.player.busy or self.enemy.busy or self.partner.busy:
            return
        kind = self.kind
        if kind == GANG and 0 in self.gang:
            self.ending.flag = 1
        elif kind & (BOSS | RAGE | ROBOT) and self.enemy.hp == 0:
            self.ending.flag = 1

    def victory(self):
        p, g, e = self.player, self.partner, self.enemy
        p.flag = LOCKED
        if self.mode == ROBOT:
            yield from self.say(90, 0x8015BF84)
            yield from self.wait(120)
            self.end(0)
            return
        if self.kind != GANG:
            yield from self.say(200, 0x8015DED0, 0x8015DEEC, 0x8015DF04)
            yield from self.say(90, self.named(0x8015E0C8))
            yield from self.say(230, 0x8015DF20, 0x8015DF30, 0x8015DF54)
            yield from self.say(260, 0x8015DF70)
            loot = self.loot(0x8015E1A8, 0x8015EFE0, True)
            title = self.line(0x8015E1B4, self.overlay.u32(0x8015EFF0 + self.mod(4) * 4))
            yield from self.say(90, 0x8015E0EC, 0x8015E100, 0x8015E11C, *loot, title)
            self.end(0)
            return
        yield from self.say(260, 0x8015B1C8, 0x8015B1EC)
        yield from self.wait(50)
        yield from self.say(90, 0x8015B638, 0x8015B64C, 0x8015B668, *self.loot(0x8015B738, 0x8015E530, True))
        if not self.variant:
            self.end(0)
            return
        yield from self.wait(60)
        yield from self.say(160, 0x8015B20C)
        yield from self.say(60, self.named(0x8015B684))
        yield from self.say(270, 0x8015B228, 0x8015B24C, 0x8015B274, 0x8015B290, 0x8015B2A8, 0x8015B2C0)
        p.hp = 0
        yield from self.wait(70)
        yield from self.say(280, 0x8015B2CC, 0x8015B2E8, 0x8015B310)
        yield from self.wait(60)
        yield from self.say(90, 0x8015B690)
        yield from self.say(230, 0x8015B32C, 0x8015B350, 0x8015B360)
        p.hp = p.hp_max
        p.hp_max = min(9999, p.hp_max + 2000)
        self.show([0x8015B380, 0x8015B3A0, 0x8015B3B4], 240)
        yield from self.gate(1)
        while self.talking or p.hp < p.hp_max:
            p.hp = min(p.hp_max, p.hp + 9)
            yield
        yield from self.say(160, 0x8015B3D0)
        yield from self.say(90, self.named(0x8015B6B8), 0x8015B6D4)
        yield from self.say(280, 0x8015B3E8, 0x8015B3FC, 0x8015B424, 0x8015B444)
        yield from self.wait(129)
        self.ending.flag = 0
        if g.flag != HIDDEN:
            g.flag = 0
        g.seq = None
        g.timer = 0
        self.delay = 0
        self.rate = 1000
        self.weights[:] = [0, 0, 0, 0]
        p.flag = 0
        p.seq = None
        p.timer = 0xFFFF
        e.flag = BOSS
        e.timer = 0

    # Partner

    def partner_step(self) -> None:
        g = self.partner
        limit = PARTNER_WAIT[self.girl]
        if self.girl == 13 and g.hp < 10:
            limit = 110
        if g.timer > limit and self.idle():
            g.timer = 0
            g.flag = self.judge()
            if not g.busy:
                g.timer = self.roll(100, 50)
        if g.flag == CHARGING:
            g.count += 1
            if g.count >= CHARGE and not (self.player.busy or self.enemy.busy or self.ending.busy):
                g.flag = FIRING
        if g.flag == FIRING:
            self.run_seq(g, self.fire)
            return
        if self.ending.busy or self.girl == 14 or self.mode == ALIEN:
            return
        if self.girl == 1 and g.flag & WAITING:
            p = self.player
            if not (p.busy or self.enemy.busy) and p.hp_max // 10 < p.hp_max - p.hp:
                g.flag = 1
        if g.busy:
            self.run_seq(g, self.partner_seq)

    def judge(self) -> int:
        girl = self.girl
        a, b = self.judge_weights
        if a + b < 20:
            a = b = 100 if girl in (1, 13, 14) else 50
            self.judge_weights[:] = [a, b]
        if girl == 1:
            return WAITING
        if girl == 13:
            if self.partner.hp < 8:
                return 3
            return 2 if self.mod(2) == 0 else 1
        if girl == 14:
            return 0
        r = self.mod(a + b)
        if girl == 8 and self.delay >= 101:
            return 0
        if r < a:
            self.judge_weights[0] -= 5
            return self.partner.flag if girl == 9 else 0
        self.judge_weights[1] -= 5
        if girl == 0:
            self.enemy.timer = 0
        elif girl == 6:
            self.rate += 10
        elif girl == 10:
            self.miss_weight = 50
        elif girl == 8:
            self.delay = 360
        elif girl == 7:
            if self.kind != GANG:
                return 2
            if sum(self.charmed) == 3:
                return 0
            return 1 if self.mod(100) < 50 else 2
        elif girl == 9 and self.partner.flag == HIDDEN:
            return 2 if self.mod(5) == 0 else 3
        return 1

    def partner_seq(self):
        g, p, girl = self.partner, self.player, self.girl
        after = 0
        if girl == 0:
            yield from self.say(100, 0x8015C260)
        elif girl == 1:
            yield from self.say(150, 0x8015DAE0)
            after = LOCKED
        elif girl == 2:
            self.pick_target()
            value = self.roll(1250, 750) + 1
            yield from self.say(170, 0x8015CAC0)
            self.hurt(self.target, value)
            yield from self.wait(60)
        elif girl == 3:
            yield from self.say(90, 0x8015D650)
            yield from self.wait(120)
            if self.kind & (BOSS | RAGE):
                self.hurt(3, self.roll(1000, 500) + 1)
            else:
                for i in range(3):
                    self.hurt(i, self.roll(600, 300) + 1)
            span = min(p.hp // 4, 100)
            self.hurt(33, self.roll(span, span))
            yield from self.wait(60)
        elif girl == 4:
            value = self.roll(75, 125) + 1
            yield from self.say(130, 0x8015B070)
            self.hurt(33, value, heal=True)
            yield from self.wait(40)
        elif girl == 5:
            self.pick_target()
            value = self.roll(2000, 1000) + 1
            yield from self.say(90, 0x8015E3F8)
            yield from self.say(170, 0x8015E3E0)
            self.hurt(self.target, value)
            yield from self.wait(60)
        elif girl == 6:
            lines = (0x8015DC50, 0x8015DC68) if self.close_to_six() else (0x8015DC88, 0x8015DCA0)
            yield from self.say(80, *lines)
        elif girl == 7:
            if self.kind == GANG:
                start = self.mod(3)
                self.target = next((i % 3 for i in range(start, start + 3) if not self.charmed[i % 3]),
                                   (start + 2) % 3)
            else:
                self.target, g.flag = 3, 2
            yield from self.wait(143 if self.target == 0 else 200)
            if g.flag == 1:
                self.charmed[self.target] = 1
                yield from self.say(140, 0x8015CF10)
            else:
                yield from self.say(100, 0x8015CF2C)
        elif girl == 8:
            yield from self.say(160, 0x8015DBA0, 0x8015DBB8)
            yield from self.say(130, 0x8015DBCC if self.kind == GANG else 0x8015DBE8)
        elif girl == 9:
            if g.flag == 1:
                yield from self.wait(80)
                yield from self.say(60, 0x8015AE20)
                after = HIDDEN
            elif g.flag == 2:
                yield from self.wait(65)
            else:
                yield from self.wait(85)
                yield from self.say(70, 0x8015AE34)
                after = HIDDEN
        elif girl == 10:
            yield from self.wait(60)
            yield from self.say(180, 0x8015AEB0, 0x8015AEC0)
            cry = (0x8015AED4, 0x8015AEEC) if self.kind == GANG else (0x8015AF10, 0x8015AF24)
            yield from self.say(200, *cry)
        elif girl == 13:
            if g.flag == 3:
                yield from self.say(60, 0x8015AC88)
                g.hp = g.hp_max
            else:
                lines = (0x8015AC30, 0x8015AC44) if g.flag == 1 else (0x8015AC60, 0x8015AC70)
                yield from self.say(60, *lines)
                yield from self.wait(90)
                g.hp = 7
                yield from self.wait(60)
        yield from self.wait(20)
        g.flag = after
        g.timer = 0

    def fire(self):
        yield from self.wait(360)
        self.enemy.hp = 0
        yield from self.wait(60)
        self.player.flag = LOCKED
        yield from self.say(90, 0x8015CFF0, 0x8015D00C)
        yield from self.wait(60)
        yield from self.say(60, 0x8015CFD8)
        yield from self.wait(120)
        yield from self.say(200, 0x8015CFB0)
        yield from self.wait(60)
        self.end(0)

    # Host

    def autopilot(self) -> int:
        """Headless player: use the skill when ready, guard when hurt, otherwise attack."""
        p = self.player
        if self.held:
            return 0
        if p.flag & MENU:
            want = 0
            if self.enemy.busy or p.hp * 4 < p.hp_max:
                want = 1
            elif self.ready:
                want = 2
            return festival.PAD_CIRCLE if self.cursor == want else festival.PAD_DOWN
        return festival.PAD_CROSS if self.talking else 0

    def status(self) -> str:
        p, e = self.player, self.enemy
        enemy = self.text(ENEMY_NAMES[self.kind])
        if self.kind == GANG:
            foe = "/".join(map(str, self.gang))
        elif self.kind == ALIEN:
            foe = f"{min(100, self.partner.count * 100 // CHARGE)}% charged"
        elif self.kind & 0xF0000:
            foe = "?"
        else:
            foe = str(e.hp)
        text = f"{self.surname} HP {p.hp}/{p.hp_max}  {enemy} {foe}"
        if self.girl != 14:
            text += f"  {self.ctx.girl_surname(self.girl)} {self.partner.hp}"
        if self.has_skill:
            text += f"  skill {self.gauge}"
        if self.finished:
            text += "  lost" if self.outcome else "  won"
        return text

    def captions(self) -> list[tuple]:
        out = []
        if self.talking:
            out.append((160, 24, self.msg[self.msg_index], "#ffffff"))
        if self.player.flag & MENU:
            for i, (label, _) in enumerate(self.commands()):
                if i == 2:
                    label = self.text(SKILL_NAMES[self.skill])
                chosen = i == self.cursor
                out.append((120, 177 + i * 15, ("> " if chosen else "  ") + label,
                            "#ffd040" if chosen else "#c0c8d8"))
        return out

    def sprites(self) -> list[tuple]:
        out = []
        if self.kind == GANG:
            for i, (x, y) in enumerate(((116, 119), (59, 103), (52, 151))):
                out.append((x, y, 12, "#e070a0" if self.charmed[i] else "#d05040"))
        elif self.enemy.hp:
            out.append((64, 120, 24, "#ff3030" if self.kind == RAGE else "#d05040"))
        p = self.player
        colour = "#404858" if not p.hp else "#60c0ff" if self.guarding else "#f0f0f0"
        out.append((250 if p.busy else 268, 102, 12, colour))
        if self.girl != 14 and self.partner.flag != HIDDEN:
            out.append((276, 150, 10, "#f0a0c0"))
        return out

    def result(self) -> dict:
        return self.ctx.result(
            battle=NAMES[self.battle], partner=self.girl,
            skill=self.skill if self.has_skill else "none",
            turns=self.turns, hp=self.player.hp,
            outcome="lost" if self.outcome else "won",
        )


def play(ctx: festival.Context) -> dict:
    if ctx.choice is None and ctx.picker is not None:
        ctx.choice = ctx.pick(list(NAMES), [name.title() for name in NAMES.values()])
    return festival.run(ctx, Battle(ctx))
