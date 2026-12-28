# Evidence

Index: [README.md](README.md).

Prefer the player's dump and runtime behaviour. Mark every finding:

| Mark | Meaning |
|---|---|
| Confirmed | Seen on the local Rev 4 dump or in native runtime output |
| Highly likely | Strong dump or directory evidence, not yet a full runtime proof |
| Possible | A working host stand-in, or two dump readings that still fit |
| Speculation | A guess. Do not transpose a rule from this mark |

## What belongs in these pages

- Disc identities, hashes, LBAs, RAM addresses, table shapes
- Runtime files that read those facts
- Gaps that later phases still need

## What stays out

- Disc images, extracted files, BIOS files
- Japanese script dumps and copied text banks
- Screenshots of the game
- GPL port source

The sibling folder `../Tokimeki Memorial Forever with You` is the Rev 4
research base. Do not copy its extracted files into this repository.

## How to add a finding

1. Read it from the player's dump or from native runtime output.
2. Mark the confidence.
3. Put the address, table, or rule on the matching docs page.
4. Point at the runtime file that uses it.
5. Leave the dump unchanged.

Rev 4 (`SLPS-00065`, `VER143`) is the first fully supported dump.
