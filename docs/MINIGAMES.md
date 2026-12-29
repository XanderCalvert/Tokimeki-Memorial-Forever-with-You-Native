# Minigames

Index: [README.md](README.md). Runtime: `runtime/minigame.py`. Host:
`--minigame`. Sports-day loops: [SPORTS_DAY.md](SPORTS_DAY.md).

Confirmed on the local Rev 4 dump: overlays load at `0x80132000`.
`--minigame` lists the catalogue and resolves text through the
dictionary, with Japanese fallback.

| ID | Overlay map | Text / files | Rules on PC |
|---|---|---|---|
| `sports-day` | Confirmed `TAIIKU.EXN` | `TAIIKU/TAI_TX.BIN`, spoon/kari/ninin/tama banks | All four events finish and pay their rewards |
| `folk-dance` | Confirmed `TAIIKU.EXN` | `TAIIKU/F_DANCE.BIN` | Three partners dance and gain friendship |
| `practice-match` | Confirmed `RENSYU.EXN` | `SHIAI/SIAI_TX.BIN` and club banks | Five club matches finish and pay their rewards |
| `twinbee` | Confirmed `TT.EXN` | `BUNKA/TWINBEE.BIN` | Four stages and bosses, timed |
| `fortune` | Confirmed `BUNKASAI.EXN` | `BUNKA/URANAI.BIN` | Blood-type compatibility with one girl |
| `goldfish` | Confirmed `EN_NICHI.EXN` | `EN_GAME/KINGYO.BIN` | Scoop fish until the scoop tears |
| `shooting` | Confirmed `EN_NICHI.EXN` | `EN_GAME/SHATEKI.BIN`, `SERIFU/DATE_*.BIN` | Five shots at moving prizes |
| `rpg-battle` | Confirmed `RPG_BAT.EXN` | overlay messages, `BATTLE/*.BIN` | Seven battles with commands, partners, and club skills |
| `taco` | Confirmed `TACO.EXN` | overlay labels, `TACO/*_MTX.NBN` | Three stages and bosses against a clock |

`TACO.EXN` holds the ASCII labels GAME START, SCORES, and GAME OVER.
`F_DANCE.BIN` starts with text, not code.

Sports-day menus use the `0x71` choice separator. `TAIIKU.EXN`
`0x80132B90` reads the `TAI_TX.BIN` groups at `0x801F0164`. Practice-match text
names the five club days and opponent schools.

Confirmed on the local Rev 4 dump: scene `0x73` loads
`/CDROM/EXEDIR/RENSYU.EXN` from LBA `0x97CA`. The overlay loads
`SIAI_TX.BIN` twice, then `SIAI_Y.BIN`, `SIAI_F.BIN`, `SIAI_T.BIN`,
`SIAI_S.BIN`, and `SIAI_B.BIN`. `MASTER.EXN` is the club-master
overlay. Scene `0x73` starts at `0x8007879C` when the day is the third
Sunday and the month divides by 3.

Club nibble `0x800E6244 >> 12` selects the five sports clubs. Slot,
bank, LBA, and sector count come from the overlay loads. The
`SIAI_TX.BIN` day lines name the same order.

| Club | Nibble | Slot | Bank | LBA | Sectors |
|---|---|---|---|---|---|
| baseball | 6 | 0 | `SIAI_Y.BIN` | `0xB03E` | `0x1B` |
| soccer | 7 | 1 | `SIAI_F.BIN` | `0xAFE7` | `0x1A` |
| tennis | 8 | 2 | `SIAI_T.BIN` | `0xB01C` | `0x1B` |
| swim | 9 | 3 | `SIAI_S.BIN` | `0xB001` | `0x1B` |
| basketball | 10 | 4 | `SIAI_B.BIN` | `0xAFCC` | `0x1B` |

Each club record is two halfwords at `0x800E67BC + club * 4`. The first
is strength. The second keeps a win count in its low nibble. New-game
init clears those records. Club activity can raise strength by 1 at
`0x800746C4` or by 6 at `0x80077428`.

Mode `0x8013325C` copies 11 thresholds from `0x80134378`: 30, 60, 90,
120, 150, 180, 210, 240, 270, 300, 330. The signed gap is strength minus
the threshold for the current win nibble. The tier is:

| Gap | Tier |
|---|---|
| below -30 | 0 |
| -30 to -11 | 1 |
| -10 to -1 | 2 |
| 0 to 9 | 3 |
| 10 to 29 | 4 |
| 30 or more | 5 |

A tier of 3 or more wins. The five beat flags are shuffled with BIOS
`rand`, and a winning tier first swaps the first and last flags so the
last beat is a win. Club 9 plays a single beat that matches the result.
The overlay does not read the pad; presentation waits use EXE
helpers. `--minigame practice-match --club` runs that resolution on PC.
`--event` sets the club strength, which is 0 on a new game.

`0x80132000` sets the `SIAI_TX.BIN` dialogue groups. Group `slot` names
the club, `5 + wins` the opponent, and 16 starts the match. Group 17
announces a win and `18 + wins` a loss. Groups 29 to 36 give the
player's reaction by strength gap.
The host RNG stands in for BIOS `rand`, so the beat order is a host
stand-in.

A win advances the win nibble with wrap at 16 and adds 2 to girl field
`0x1BE` for girls 0-12. A loss adds 10 to guts `0x800E626A` and 10 to
stress `0x800E626E`. If the partner byte is not `0xFF`, that girl field
`0x1C2` gains 2. The PC match leaves the partner at `0xFF`; the spectator
pick is listed under [Gaps](#gaps). A loaded save keeps the guts,
stress, and girl writes, with stats capped at 999 as in the other
minigames.

## Shared festival helpers

`runtime/festival.py` reads dialogue banks and girl relations. Confirmed
on the local Rev 4 dump: a bank has a group table of line-pointer arrays
and a kind table of byte arrays, and kind 255 ends a group. `0x800859C0`
plays one group and moves on to the next. `0x80051A98` grades a girl
from friendship (`0x80052CB8`, field `0x1C2` scaled by `0x800B4070`) and
affection (`0x80052678`, field `0x1BE` scaled by `0x800B3FD0` plus stat
modifiers). `0x80084718` fills the names that `P` and `G` insert.
English entries can insert the same names with `{P}` and `{G}`.

`--girls 0,1,2` sets which girls are eligible for a minigame run, and
`--seed` sets the host RNG.

Frame-stepped minigames open a keyboard window: arrows move, and Z, X,
C, and V stand for Square, Cross, Circle, and Triangle. `--headless`
runs each game's autopilot instead. The autopilot is a host stand-in for
a player.

## Folk dance

`runtime/dance.py`. Confirmed on the local Rev 4 dump: the loop at
`TAIIKU.EXN` `0x80132000` walks 43 substates from `0x80148C10` and loads
`F_DANCE.BIN` (LBA `0xB6DC`) at `0x801E8000`. It gathers eligible girls
0-10 and ends at once when fewer than three are eligible. Girl 0 and two
other eligible girls are shuffled into the order at `0x801491C0`.

Substates 7-9 play groups 0, 1, and 2 in turn. Each girl then speaks
group `girl * 3 + 5` for relation 0-1, `+ 6` for 2-3, or `+ 7` for 4.
Groups 1 and 2 lead into the second and third girls. When the third
girl's field `0x1C6` is 76 or more, or her relation is 4, group 4
replaces her line and group 3. All three girls gain `0x1C2` +1.

A new game has only girl 0 eligible among girls 0-10, so pass `--girls`
to run the dance on its own.

## TwinBee

`runtime/twinbee.py`. Confirmed on the local Rev 4 dump:
`BUNKASAI.EXN` `0x8015106C` plays the `TWINBEE.BIN` instructions and
starts `TT.EXN`. The scene table at `0x801564B0` runs play at
`0x80136C64`. `0x801369F4` picks each stage's wave script, ground script,
and boss.

- Scroll speed `0x8013D160` eases toward a target set by the ship's
  height, from 0.5 to 3 pixels a frame. The boss arrives at scroll 1025.
- The ship has two spare lives. Square fires one of two shots, and Cross
  drops one of two missiles that lock onto ground targets ahead.
- Waves spawn eight enemy patterns. Ground turrets fire once when their
  animation ends. A destroyed turret leaves a screen-clearing bomb when
  the clock's hundredths read 00, or a three-way shot at 33.
- Bells cycle through `0x80155B10` as they are shot: twin shot, speed,
  options, and a speed drop.
- The four bosses have 96, 96, 128, and 224 health. A shot takes 2, a
  twin shot 4, and an option shot 1. Their parts, shields, and attack
  patterns follow the overlay.
- The result at `0x800E7C1E` is the number of bosses beaten.

The PC run skips the title, config, and ranking screens. Trio enemies
aim from their spawn point, where the original reads a stale slot
position. Highly likely: one host frame matches one original frame.

## Fortune

`runtime/fortune.py`. Confirmed on the local Rev 4 dump:
`BUNKASAI.EXN` `0x8015AF90` loads `URANAI.BIN`. With no companion, or
when girl 0 or 2 is in club 3 at relation 4 and the player is outside
club 3, group 0 asks for an eligible girl from 0-10. Group 1 names her,
both names and blood types appear, and group 2 computes the result.

`0x8015B82C` indexes `0x80160B50` by the girl's blood type and the
player's. Girl 2 in club 3 gives the special result when the player is
outside club 3. Groups 3-6 report good, normal, bad, and special.
`NAME_ENT.EXN` `0x80138F60` fixes the other girls' blood types and sets
their clubs from Shiori's birthday.

`--choice` picks the girl and `--event` brings a companion. The host RNG
stands in for BIOS `rand` when a girl's club is rolled.

## Goldfish

`runtime/goldfish.py`. Confirmed on the local Rev 4 dump:
`EN_NICHI.EXN` `0x80132000` runs the goldfish loop at `0x801320C0` in
year 95, and `0x8013232C` loads `KINGYO.BIN`.

- The d-pad moves the scoop 2 pixels a frame, or 3 with Cross held.
- Holding Circle dips the scoop for 2 wear, plus 16 or 32 for each fish
  under it. A dipped scoop wears by 1 every 25 frames.
- Letting go lifts every fish within 16 pixels. A fish close to the
  centre adds 16 wear, or 80 for the rare fish.
- Ten slots swim and turn at random. Shy fish flee a dipped scoop.
- At 80 wear the scoop tears and drops the fish it was lifting. The
  result at `0x80136420` shows both counts. With no catch the overlay
  plays a voice and shows one fish.

The PC run skips the voiced intro and the hidden cheat. The host RNG
stands in for BIOS `rand`.

## Shooting gallery

`runtime/shooting.py`. Confirmed on the local Rev 4 dump:
`EN_NICHI.EXN` `0x80136C90` runs outside year 95 and loads
`SHATEKI.BIN`. `DATE.EXN` `0x8013A0C0` starts it in year 96.

- The cursor moves 3 pixels a frame, the default speed from
  `0x8006B9D0`. Circle fires one of five shots.
- A power bar cycles every 29 frames and sets the shot's speed from 1 to
  7. The shot lands where the cursor was when it was fired.
- `0x80138334` tests twelve prizes from the front lane back. The right
  edge of the upper bounds is compared with the last shot's position.
- `0x80139014` moves three lanes. A quarter of the prizes are drawn from
  the eligible girls.
- `0x80137BA4` grades the five shots. Five of the partner's own prize,
  or five of prize 16 for girl 2, give result 3. Any other five hits give
  result 1, and a miss gives result 4. Rev 4 never stores results 0 or 2.
- `DATE.EXN` `0x8013A62C` adds 1 to `0x1C2` for result 1 and 5 to
  `0x1BE` for result 3, then plays the partner's reaction.

`--partner` picks the girl. Possible: girl 11 joins the prize pool when
she is eligible, and the mascot flags for prizes 31 and 32 are left off.

## RPG battle

`runtime/rpg_battle.py`. Confirmed on the local Rev 4 dump: `RPG_BAT.EXN`
`0x8014E780` reads the battle number from `0x80122BB0`, and `0x8014E8F4`
writes the result back. `--choice` picks the battle.

| `--choice` | Battle | Caller |
|---|---|---|
| 1, 2, 3 | Snake, deer, bear | `SHUGAKU.EXN` `0x8013A5A0` |
| 4 | Delinquents | `DATE.EXN` `0x8013CA30` |
| 5 | Delinquents, then the boss | `DATE.EXN` `0x8013C898` |
| 6 | Robot | `GEKO.EXN` `0x8013B360` |
| 7 | Alien | `SHUGAKU.EXN` `0x801359A4` |

- `0x80144010` sets player HP to ten times condition. The club skill comes
  from the last club record with bits 25-26 set; skill 11 needs every club
  strength at 0. `--event` grants a skill because saves keep no club
  records. Battle 5 grants skill 11 by default, as `DATE.EXN` does for a
  player with no club strength.
- The command menu opens after 120 frames. Attack and defend charge the
  skill gauge; a skill spends 100. Defending heals 5% after 151 frames.
- `0x801495DC` rolls attack damage from sports. `0x80148F70` rolls each
  of the twelve club skills. Skills 1, 2, 5, and 6 hit all three
  delinquents.
- `0x80144C84` picks delinquent actions from weighted tables. `0x801447E0`
  scales boss and alien damage by guts. The boss opens the menu during an
  attack so the player can defend.
- `0x80147930` decides whether the partner acts. `--partner` picks the
  companion; animal battles take 13 or nobody, and the alien battle takes 2.
- Animal battles end with a scripted rescue. The alien battle is won by
  holding out until the partner's charge reaches 10801.
- `DATE.EXN` `0x8013CBF4` adds 2 to the partner's `0x1BE` for a win, plus
  3 to every eligible girl after the boss, or 5 stress for a loss.
  `SHUGAKU.EXN` `0x80135DB8` rewards the alien battle with `0x1BE` +1 and
  `0x1C2` +2 for a win, or `0x1C2` +1 for a loss.

Messages are joined from overlay fragments. A translated fragment can
place the player name, partner name, or number with `{p}`, `{G}`, and
`{n}`. Possible: animation and voice lengths are shortened to the message
timings, and pause and its button codes are left out.

## TACO

`runtime/taco.py`. Confirmed on the local Rev 4 dump: `TACO.EXN`
`0x80132000` dispatches its states through `0x8015D410`. GAME START leads
through three stages (`0x80138250`, `0x80138420`, `0x80138650`), each
followed by a boss (`0x801480B0`, `0x80148FE0`, `0x80149F90`).

- The player has 18000 frames and a 255-point shield. An enemy bullet
  costs 4 shield and a collision costs 12. Rolling makes the player
  briefly invulnerable.
- Circle fires and Cross drops a bomb by default. The options screen
  changes those buttons, the roll buttons, and automatic fire.
- A wingman flies alongside and fires its own shots. Destroyed enemies
  drop weapon changes, missiles, bombs, shield, and score bonuses.
- Enemies use records 16 to 62. `0x8013BA94` scores hits from
  `0x8015F514`, or a flat 400, 200, or 800 on the three bosses.
- Each boss is a rig of nodes posed from `TACO/BS01_MTX.NBN`,
  `DRA_MTX.NBN`, and `TAKO_MTX.NBN`. Its hit parts follow those nodes.
- The run ends with MISSION COMPLETE after the third boss, TIME OVER when
  the clock runs out, or GAME OVER when the shield is gone or Start is
  pressed.
- `0x80138AFC` adds the round, time, bomb, and shield bonuses and caps the
  total at 9999999. A top-three score opens the three-letter name entry.

In the window, Q and E roll, A and D roll with the R2-L2 option, and
Enter is Start. The PC run opens on the menu and ends after the ranking
screen. The intro, title, attract mode, and the OPERATIONS tutorial are
left out, and the ranking lasts for one session. Possible: missile
targeting `0x801407D4` compares an unset stack value, so the first
eligible target is taken, and boss 2 movement `0x801536BC` uses the last
head index for a register left by the previous call.

## Gaps

Sports-day gaps are in [SPORTS_DAY.md](SPORTS_DAY.md#gaps).

### Hub and saves

- Only sports day starts from the hub. Folk dance, practice matches,
  TwinBee, fortune, goldfish, the shooting gallery, RPG battles, and TACO
  start from `--minigame`. Each still needs wiring to its original
  caller, such as the third-Sunday gate for practice matches,
  `BUNKASAI.EXN` for TwinBee, `DATE.EXN` for the shooting gallery, and
  the callers in the RPG battle table. The callers for folk dance,
  fortune, goldfish, and TACO still need to be traced.
- Results that the original hands back to its caller, such as the TwinBee
  boss count at `0x800E7C1E` and the RPG battle result at `0x80122BB0`,
  are only reported.
- Club records at `0x800E67BC` are not kept in a save. Practice-match
  strength and RPG club skills come from `--event` for now.
- The frame-stepped window draws circles and captions in place of the
  dump's art, and plays no minigame music, voices, or sound effects.
- The host RNG stands in for BIOS `rand` outside TACO, and one host frame
  per original frame is Highly likely.

### Practice matches

- `0x80132390` picks a girl to watch the match, and her lines play before
  and after it. The PC match runs without her.
- A win nibble above 10 indexes past the 11 copied thresholds; that stack
  read is not Confirmed.

### Festival games and shooters

- TwinBee skips the title, config, and ranking screens, and trio enemies
  aim from their spawn point.
- Goldfish skips the voiced intro and the hidden cheat.
- Shooting gallery: girl 11 joining the prize pool is Possible, and the
  mascot flags for prizes 31 and 32 are left off.
- RPG battles shorten animations and voices to the message timings and
  leave out pause and its button codes.
- TACO leaves out the intro, title, attract mode, and OPERATIONS tutorial,
  and keeps its ranking for one session. Missile targeting `0x801407D4`
  and boss 2 movement `0x801536BC` are Possible.
