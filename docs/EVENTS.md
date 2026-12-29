# Events and conversations

Index: [README.md](README.md). Runtime: `runtime/event.py`,
`runtime/scene.py`. Host: `--scene`.

## First encounter

Confirmed on the local Rev 4 dump: `EXEDIR/GEKO.EXN` writes the
`SERIFU/GEKO.BIN` outer table at `0x801996B8`. Inner tables point at
record pointers into GEKO units. The speaker label lives in `PSX.EXE`
at offset `0x71850`.

`--scene` walks dump groups for the first Shiori encounter, keeps the
`0x71` choice and both following branches, and inserts the given name
at `0x50`. The group order for this encounter is Highly likely:
opening groups 12 and 13, then branch groups 14 and 15 or group 16.

## Gaps

- `EVENT/*.BIN` bytecode
- April 4–12 opening stretch
- Hub-to-event handoff
- Later conversations beyond the first Shiori encounter
