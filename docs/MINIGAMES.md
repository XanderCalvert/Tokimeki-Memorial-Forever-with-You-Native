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
| `practice-match` | Confirmed `RENSYU.EXN` | `SHIAI/SIAI_TX.BIN` and club banks | Not Confirmed |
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
Sunday and the month divides by 3. The five club loops are not
Confirmed.

## Gaps

Every catalogue entry other than the four sports-day loops still needs
a dump-backed start and finish. The practice-match loops are not
Confirmed.
