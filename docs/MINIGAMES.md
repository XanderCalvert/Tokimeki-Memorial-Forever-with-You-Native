# Minigames

Index: [README.md](README.md). Runtime: `runtime/minigame.py`. Host:
`--minigame`. Sports-day loops: [SPORTS_DAY.md](SPORTS_DAY.md).

Confirmed on the local Rev 4 dump: overlays load at `0x80132000`.
`--minigame` lists the catalogue and resolves text through the
dictionary, with Japanese fallback.

| ID | Overlay map | Text / files | Rules on PC |
|---|---|---|---|
| `sports-day` | Confirmed `TAIIKU.EXN` | `TAIIKU/TAI_TX.BIN`, spoon/kari/ninin/tama banks | All four events finish and pay their rewards |
| `folk-dance` | Highly likely `TAIIKU.EXN` | `TAIIKU/F_DANCE.BIN` | Not Confirmed |
| `practice-match` | Confirmed `RENSYU.EXN` | `SHIAI/SIAI_TX.BIN` and club banks | Five club matches finish and pay their rewards |
| `twinbee` | Highly likely `BUNKASAI.EXN` | `BUNKA/TWINBEE.BIN` | Instructions only |
| `fortune` | Highly likely `BUNKASAI.EXN` | `BUNKA/URANAI.BIN` | Not Confirmed |
| `goldfish` | Highly likely `EN_NICHI.EXN` | `EN_GAME/KINGYO.BIN` | Not Confirmed |
| `shooting` | Highly likely `EN_NICHI.EXN` | `EN_GAME/SHATEKI.BIN` | Not Confirmed |
| `rpg-battle` | Highly likely `RPG_BAT.EXN` | battle banks | Not Confirmed |
| `taco` | Confirmed `TACO.EXN` | overlay labels, `TACO/*.TMD` | Menu labels only |

`TACO.EXN` holds the ASCII labels GAME START, SCORES, and GAME OVER.
`F_DANCE.BIN` starts with text, not code.

Sports-day menus use the `0x71` choice separator. Practice-match text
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
`rand`. Club 9 then forces the first flag to 1 on a win and 0 on a
loss. The overlay does not read the pad; presentation waits use EXE
helpers. `--minigame practice-match --club` runs that resolution on PC.
The host RNG stands in for BIOS `rand`, so the beat order is a host
stand-in.

A win advances the win nibble with wrap at 16 and adds 2 to girl field
`0x1BE` for girls 0-12. A loss adds 10 to guts `0x800E626A` and 10 to
stress `0x800E626E`. If the partner byte is not `0xFF`, that girl field
`0x1C2` gains 2. The PC match leaves the partner at `0xFF` until girl
relationship fields are kept in the save. A loaded save keeps the guts,
stress, and girl writes.

## Gaps

Every catalogue entry other than sports day and the five club practice
matches still needs a dump-backed start and finish. A practice-match
win nibble above 10 indexes past the 11 copied thresholds; that stack
read is not Confirmed. The hub does not yet start the match from the
third-Sunday date gate. Club records are not yet kept in a save.
