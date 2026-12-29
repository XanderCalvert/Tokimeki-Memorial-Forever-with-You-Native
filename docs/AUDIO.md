# Audio and movies

Index: [README.md](README.md). Runtime: `runtime/sound.py`,
`runtime/cdda.py`, `runtime/xa.py`, `runtime/vab.py`, `runtime/seq.py`,
`runtime/movie.py`.

## Dump sources

Confirmed on the local Rev 4 dump:

| Kind | Source |
|---|---|
| CD-DA | Track 2 AUDIO |
| XA voice | `/CDROM/XA_G/*.XA`, Form 2 |
| Sample banks | `.VH` starts with `pBAV`; `.VB` holds SPU ADPCM |
| Sequenced music | `.SEQ` keeps an 80-byte Konami prefix, then `pQES` |
| Movies | `/KONAMIC3.STR` and `/OPENXA.STR`, magic `0x0160` |

XA coding `0x04` is used by heroine clips and `ETC.XA`. Coding `0x01`
is used by `BGM378.XA` and STR movie audio. Clip boundaries follow the
sector file number.

`PSX.EXE` character slot 0 points at `FUJISAKI.XA` and `FUJI_VOL`.
`--scene` plays `FUJI_VOL` with the first encounter.

Decoded audio and video are not committed.

## Gaps

- First-encounter voice clip ID
- Scene-accurate XA timing beyond the current host playback
- Minigame music and effects
