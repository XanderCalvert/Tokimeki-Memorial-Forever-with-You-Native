# Names and saves

Index: [README.md](README.md). Runtime: `runtime/player.py`,
`runtime/save.py`, `runtime/host.py --boot` and `--hub`.

Findings are Confirmed on the local Rev 4 dump unless marked.

## Name entry

`NAME_ENT.EXN` loads at `0x80132000`. Its inner state at `0x800E725A`
runs surname, given name, nickname, birthday and blood type, summary,
then leave. Shiori's birthday and blood type follow (Highly likely as a
separate outer mode at `0x80138488`).

| Field | RAM | Original cells |
|---|---|---|
| Full name | `0x800E6214` | surname + given name |
| Surname | `0x800E6224` | 3 |
| Given name | `0x800E622C` | 3 |
| Nickname | `0x800E6234` | 5 |
| Player birthday and blood | `0x800E6248` | |
| Shiori birthday and blood | `0x800E631C` | |

The birthday halfword holds month in bits 0–3, day in bits 4–8, and
blood type in bits 9–10: A=1, B=2, AB=3, O=0. February ends at 28.

An empty name takes one of 15 defaults in the overlay, at `0x8014CE9C`,
`0x8014CF14`, and `0x8014CF8C`. An unset birthday is rolled. An unset
blood type rolls A, B, or AB.

PC names may be longer than the original cells. The keyboard replaces
the kana grid.

## Starting fields

`0x80138F60` picks a row from both blood types and writes three fields
for Shiori: `0x1C2`, `0x1BE`, and `0x1C6`. The index table is at
`0x8014D06C` and the rows are at `0x8014D07C`. It also stores
`(day * 3 + month) % 11` from her birthday in the high nibble of
`0x800E631A`. What these fields mean is not Confirmed.

`0x80139440` then compares the names with special entries in the
overlay. Three of them set all nine stats to 573, 0, or 999. The PC
build applies those three.

## PC saves

A save is `slotNN.json`, slots 1 to 15, in `saves/` or the folder given
by `--save-dir`. `saves/` is ignored by git. The writer refuses the dump
folder. A save holds the date, fractional stats, club, condition,
names, birthdays, blood types, and girl fields. It holds no dump text
apart from any default name the player accepted.

The loader refuses a broken save, an unknown version, or a save from
another dump. Writing replaces the slot in one step, so a failed write
keeps the previous save.

The hub offers Save on any day. When the original allows saving is not
Confirmed.

## Original memory-card save

Original memory-card images are left aside. This layout is recorded for
a later importer. The file is `bu00:BISLPS-00065` plus a slot suffix,
one 8192-byte block, with slots 1–15 and a system file 0.

| Block offset | Content |
|---|---|
| `0x0` | `SC` header, title at `0x4`, palette at `0x60`, icon at `0x80` |
| `0x200` | payload, `0xF00` bytes |
| `0x1100` | second copy of the payload |

The first word of the payload is the sum of its remaining bytes. The
loader at `0x80055A68` tries the first copy, then the second. Main
payload blocks:

| Block offset | RAM | Size |
|---|---|---|
| `0x28C` | `0x800E6214` names, birthday, stats | `0x7C` |
| `0x308` | `0x800E630C` 16 girls of 56 bytes | `0x380` |
| `0x81C` | `0x800E68AE` | `0x800` |

## Gaps

- One special name changes girl fields. It is not applied yet.
- Code at `0x80139040` adjusts the other girls' starting fields. It is
  not decoded.
- Minigames still start from their own girl fields, separate from the
  hub save.
- The kana grid's third page is not decoded.
