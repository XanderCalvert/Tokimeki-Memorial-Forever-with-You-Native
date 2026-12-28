# Graphics

Index: [README.md](README.md). Runtime: `runtime/gfx.py`, `runtime/bs.py`,
`runtime/tim.py`, `runtime/nbn.py`, `runtime/bustup.py`. Host: `--scene`
and `--hub`.

## Dump sources

Confirmed on the local Rev 4 dump:

| Use | File |
|---|---|
| Dialogue street | `BS/D_01_49.BS` |
| Dialogue bust | `BUSTUP/HU01.BIN` |
| Hub bedroom, day | `BS/X_02_07.BS` |
| Checker and command icons | `FUKUTEST/MAINROM.NBN` |
| Date, weekday, and stat glyphs | `FUKUTEST/EXAMINE.NBN` |
| Palettes | `PSX.EXE` |

Screens are composed at 320x240. Extracted art is not committed.

## Native path

The host draws those dump files for the first Shiori encounter and the
first hub. Layout follows the original composition. Exact MIPS
placement is not Confirmed.

## Gaps

- Night lighting for the hub bedroom window
- Exact sprite placement from overlay MIPS
- Minigame art beyond the current PC race lanes
