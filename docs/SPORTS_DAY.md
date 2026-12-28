# Sports day

Index: [README.md](README.md). Catalogue: [MINIGAMES.md](MINIGAMES.md).
Runtime: `runtime/taiiku.py`. Host: `--minigame sports-day`.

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
| Ball rolling | `--choice 2 --event 1` | LBA `0xBA1E`, `TAMA.BIN` | Player loop yes |

## Shared race numbers

Scavenger and spoon use the same sports gain table. Sports 40 gives
gain 256 and vmax `0x18000`. Pad mash uses trigger `0x20`. Spoon
steering uses held masks `0x5` and `0xA`.

Three-legged sports thresholds are 180/100/65/30. New-game sports 40
uses step 9 and vmax `0x1A000`.

Ball rolling walks sprite 96 with held d-pad mask `0xF000` and mashes
`0x20` when side is 1 and
`abs((ball_x >> 3) - player_x) + (abs((ball_y >> 3) - player_y) >> 2)
<= 32`. Sports 40 uses vmax `0x10000`. The course finishes when world
state 6 sees halved distance high `>= 256`.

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

Delivery places sprite 30 Y with `94D8 * 32 - scroll + 480`.

Finish check `0x80138014` records rank bytes at `0x801494E0`. After a
completed hunt the host sets `94E0` to 1.

## Results `0x3104`

State 0 resets the timer. State 1 waits on fade-in `0x800862D0`.
State 2 waits until four sprite Y values are `>= -159`. State 3 waits
121 frames. State 4 waits until `0x80046120` returns 2 from byte
`0x80125284`. State 5 waits 121 frames, then resets the timer. State 6
waits on fade-out `0x80086250`, then writes stats and calls
`0x80042808`.

The host treats CD status as ready after the state 1 fade-in. That
ready frame is not Confirmed. Sprite Y for sprites 31–33 currently
reuses race runner screen Y, which is Possible.

If `94DC < 11`, that girl field `0x1C2` gains 2. Otherwise the host
indexes table `0x801497C4` with `94EC` and adds 1. If `94E0 == 1`,
girls 0–12 field `0x1BE` gain 6. Else if `94E1 == 1`, they gain 3.

New-game girl init sets eligibility bit 1 on girls 0 and 12. The
picker scans girls 0–10, so new-game `94EC` comes from map
`0x80149858` entry 0, value 10. Table `0x801497C4` entry 10 is girl 0.
A successful new-game hunt therefore adds +1 to girl 0 `0x1C2` and +6
to girls 0–12 `0x1BE`.

## Aftermath `0x1494`

States 0–6 tear down the event and call `0x80042808` to leave the
scavenger. State 4 loads 149 sectors from LBA `0x9B94`. The host
currently advances one aftermath state per frame and does not play
that CD load. Helper duration is not Confirmed.

## Gaps

- Spoon CPU balance visuals at overlay `0x155D8`
- Ball-rolling partner balls and countdown
- Host RNG stands in for BIOS `rand`, so exact CPU stumble frames and
  `94D8` / `950A` choice are Possible
- Physical Cross versus bit `0x20`, and physical Left/Right versus
  masks `0x5` / `0xA`, are not fully Confirmed. PC uses Space and the
  arrow keys.
