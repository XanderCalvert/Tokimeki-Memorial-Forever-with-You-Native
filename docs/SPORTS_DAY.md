# Sports day

Index: [README.md](README.md). Catalogue: [MINIGAMES.md](MINIGAMES.md).
Runtime: `runtime/taiiku.py`, `runtime/tama.py`. Host: `--minigame sports-day`.

Confirmed on the local Rev 4 dump: `TAIIKU.EXN` loads at `0x80132000`,
reads sports-day text through `0x8018F000`, and reads the sports stat
at `0x800E625E`. Pad trigger action is bit `0x20` at `0x800E70D8`.

CD helper `0x8004634C` takes sector count in `a0`, destination in `a1`,
and LBA in `a2`. Spoon and ball rolling both load 185 sectors, so
identity uses the LBA in `a2`.

| Loop | Host | Load | Finish on PC |
|---|---|---|---|
| Spoon relay | `--choice 0` | LBA `0xB8B7`, `SPOON.BIN` | Yes |
| Scavenger hunt | `--choice 1` | LBA `0xB6DE`, 193 sectors, `KARI.BIN` | Yes, through aftermath |
| Three-legged | `--choice 2 --event 0` | LBA `0xB7C7`, `NININ.BIN` | Yes |
| Ball rolling | `--choice 2 --event 1` | LBA `0xBA1E`, `TAMA.BIN` | Yes, with any partner |

## Shared race numbers

Scavenger and spoon use the same sports gain table. Sports 40 gives
gain 256 and vmax `0x18000`. Pad mash uses trigger `0x20`. Bit 0 or
bit 1 of byte `0x800E6245` halves sports in all four events.

Pad bits: `0x1000` Up, `0x2000` Right, `0x4000` Down and `0x8000` Left
are Confirmed by the sprite axis each one moves. `0x20` as Circle, `0x5`
as L1/L2 and `0xA` as R1/R2 are Highly likely.

Spoon, three-legged and scavenger rank lists use 1 for the player, 2 to
4 for rivals, and 0 for empty. Ball rolling uses 0 for the player and 1
to 3 for rivals.

## Rewards

Girl record: `0x800E6150 + 56 * girl`. Third and fourth place pay
nothing. Confirmed from the writes at each address.

| Event | Overlay | 1st | 2nd |
|---|---|---|---|
| Ball rolling | `0x80139B60` | girls 0-12 `1BE` +4; partner also `1BE` +2, `1C2` +10 | +2; partner +1, +5 |
| Three-legged | `0x801434A4` | same as ball rolling | same |
| Spoon relay | `0x801460BC` | girls 0-12 `1BE` +5 | +3 |
| Scavenger | `0x801354EC` | girls 0-12 `1BE` +6 | +3 |

`--load N` runs an event on a save's sports, condition and girls.
`--save N` writes the result back; the date stays where it was.

## Spoon relay ball

Records at `0x8014A754 + 28 * runner`. The ball offset starts at 55 and
slides one pixel every 6 frames toward the sign of `lean`.

- Player, `0x80147BE8`: after 101 frames at lean 0, `rand % 100` below
  25 (40 at top speed) leans -100, and below 50 (65) leans +100. Holding
  `0xA` alone changes lean by -11 per frame, `0x5` alone by +11.
- Rivals, `0x80147854`: every 101 frames `rand & 31` picks -100, +100 or
  0. Every 11 frames they correct by 34, with chance 232, 224 or 240 in
  256.
- Drop, `0x80148218`: 101 frames down, then a start from a standstill.

## Three-legged step, `0x80144210`

States 2 to 5 want `0x5`; states 6 to 9 want `0xA`. The right press marks
the step good. The other press while the window is open is a stumble of
30 frames. A step that ends with no press is a fall.

The partner is Shiori. The original can swap in girl 1 once, when
`rand & 0x7F` is below 2, she is eligible, and `0x800E66C9` is unset.

## Ball rolling

The player and one partner push the same ball. The partner comes from
girls 0 to 10 with the eligibility bit set, and each has her own routine.
The course is 3584 long, the same as the rivals' goal `0xE00`. Rivals run
at `0x12000`, `0x14000` and `0x16000`. Each may stumble for 241 frames,
at 1 in 4096 per frame, inside `0x400-0x5FF` and `0xA00-0xBFF`.

A push counts behind the ball when
`16 - (abs(ball_x - x) >> 2) >= abs(ball_y - y) - 16`. A ball that leaves
the course sends both walkers back to the middle.

Results: ball zoom, fade in, waits of 91, 181 and 241 frames, fade out,
rewards. The step table is in the `runtime/tama.py` docstring.

## Scavenger flow

Outer mode index is `0x800E7259`. Inner state is `0x800E725A`.
`0x8004284C` advances the inner state. `0x80042808` advances the outer
mode.

| Mode | Overlay | Role |
|---|---|---|
| 2 | `0x2710` | Intro: fade `0x800862D0`, wait 91, mash until scroll 320 |
| 3 | `0x2868` | Borrow: auto-scroll `0x18000` until 640, then walk and pick up |
| 4 | `0x2F00` | Return: mash until scroll 1025 and finish check `0x80138014` |
| 5 | `0x3104` | Results |
| 6 | `0x1494` | Aftermath |

Borrow walk uses EXE steps on `0x8012EBC6` / `0x8012EBCA`. Pickup
slots come from player X/Y. Trigger `0x20` works after 41 frames.
Successful pickup writes hold flag 255 and `94DC` 255.

After the pickup the player walks back for 129 frames, `0x80134D8C`,
then restarts from a standstill. `0x80134E98` adds a gain and a vmax
bonus from tables `0x80149798` and `0x8014976C`, indexed by `94EC`. Entry
10, the new-game value, adds nothing.

Each rival stops at 624, `0x8013702C`: it waits 90, 60 or 120 frames plus
`rand % 120` plus 60, walks back for 129 frames, then runs on.

Delivery places sprite 30 Y with `94D8 * 32 - scroll + 480`.

Finish check `0x80138014` records the placings in order at `0x801494E0`,
so `94E0` is who came first and `94E1` who came second.

## Results `0x3104`

State 0 resets the timer. State 1 waits on fade-in `0x800862D0`.
State 2 slides the four runners left one pixel per frame and ends when
one passes x -159. State 3 waits
121 frames. State 4 waits until `0x80046120` returns 2 from byte
`0x80125284`. State 5 waits 121 frames, then resets the timer. State 6
waits on fade-out `0x80086250`, then writes stats and calls
`0x80042808`.

The host treats CD status as ready after the state 1 fade-in. That
ready frame is not Confirmed. `0x80138A50` starts each runner at
`160 + 64 * placing`.

If `94DC < 11`, that girl field `0x1C2` gains 2. Otherwise the host
indexes table `0x801497C4` with `94EC` and adds 1. If `94E0 == 1`,
girls 0–12 field `0x1BE` gain 6. Else if `94E1 == 1`, they gain 3.

New-game girl init sets eligibility bit 1 on girls 0 and 12. The
picker at `0x80135CC8` takes one random eligible girl from 0 to 10, so
new-game `94EC` comes from map `0x80149858` entry 0, value 10. Table
`0x801497C4` entry 10 is girl 0.

## Aftermath `0x1494`

States 0–6 tear down the event and call `0x80042808` to leave the
scavenger. State 4 loads 149 sectors from LBA `0x9B94`. The host
currently advances one aftermath state per frame and does not play
that CD load. Helper duration is not Confirmed.

## Gaps

- Hold flag `0x80122D64` is set when EXE byte `0x800B3BCC` is nonzero.
  That byte turns on after 18 matching values of `0x800E70D0` against the
  list at `0x800B3B78`, so a button code is Highly likely. It allows a
  special girl through `94DC` and forces placings 3, 2, 4, 1. PC leaves
  it off.
- The three-legged swap to girl 1 and the extra mode after ball rolling
  with girl 6 (flag `0x800E66E9`) are not on PC
- Partner voices and the ball-rolling start voice are not played
- Hub start uses the `CALROM.NBN` sports-day dates in
  [CALENDAR.md](CALENDAR.md). Return from the overlay to the next hub
  day is Highly likely
- Host RNG stands in for BIOS `rand`, so exact stumble and lean frames
  are Possible
