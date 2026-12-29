# Boot

Index: [README.md](README.md). Runtime: `runtime/boot.py`, `runtime/exe.py`,
`runtime/host.py --boot`.

## Original path

Confirmed on the local Rev 4 dump: `SYSTEM.CNF` boots `PSX.EXE`. The
file is a `PS-X EXE`. Header fields on this dump:

| Field | Value |
|---|---|
| `pc0` | `0x800420D0` |
| `gp0` | `0x800EB540` |
| `t_addr` | `0x80041000` |
| payload | 665600 bytes |

Name-entry prompts and the opening narration live in
`CDROM/EXEDIR/NAME_ENT.EXN`. The memory-card check string lives in
`PSX.EXE`. Opening movies are `/KONAMIC3.STR` and `/OPENXA.STR`.

The opening narration inserts the full name at opcode `0x50`.

## Native path

PC code reads the dump, maps the executable into a RAM image, and
follows title, Game start, name entry, and opening narration. Title
menu wording was not found as dump text. The host uses Game start and
Options as PC labels for that first screen.

Name-entry prompts resolve through the dictionary. The keyboard replaces
the original kana grid. After the narration, Start opens the hub.
Continue appears on the title when a save exists. See
[SAVES.md](SAVES.md). Original MIPS is not executed.

## Gaps

- Kana grid art
- Options screen
- Memory-card images
