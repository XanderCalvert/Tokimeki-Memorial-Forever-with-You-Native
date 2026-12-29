# Known dumps

Index: [README.md](README.md). Reader: [DISC.md](DISC.md).

Identities below come from public dump records and from the Rev 4 dump
already used by the sibling research project. Hashes identify a disc.
They are not a source of game data.

Track 1 is MODE2/2352. Track 2 is CD-DA and is the same audio dump on the
1995 original pressings listed here. Confirmed on the local Rev 4 dump:
`/CDROM/DADIR/TR02.DA` points at absolute LBA 298664, Track 1 sector
count plus the 150-sector pregap. Playback reads the Track 2 bin.

| ID | Release | Serial | Header | Track 1 size | Track 1 SHA-1 |
|---|---|---|---|---:|---|
| `japan-rev1` | Japan, Rev 1 | SLPS-00065 | SLPS00065VER110 | 702104928 | `7b2f72d1319db27d0700070aa0bffe886b5ef7a4` |
| `japan-rev2` | Japan, Rev 2 | SLPS-00065 | SLPS00065VER125 | 702104928 | `f877c53d420d571694e38d4af4e9f4ea3e5f8b7e` |
| `japan-rev4` | Japan, Rev 4 | SLPS-00065 | SLPS00065VER143 | 702104928 | `0ec8e3b093291ac7ce3af2bb62beda5228f09435` |
| `japan-best` | PlayStation the Best | SLPM-86053 | SLPM-86053 | 702072000 | `00b595095e26108d0e07d76492a11aaf3f71ccf1` |

Shared Track 2 SHA-1 for those four dumps:
`6cdd8500168ab4ecb18b78ef7589586d26bc4501` (45,151,344 bytes).

## Support order

1. Detect every dump in `data/discs.json`.
2. Fully support Rev 4 first. Confirmed on the local Rev 4 dump: Track 1
   still has an ISO9660 primary volume descriptor, and `SYSTEM.CNF` is at
   LBA 23. `SYSTEM.CNF` boots `PSX.EXE` at LBA 24. A strict directory
   walk desyncs on non-conformant records, so the reader resyncs. Earlier
   notes that later pressings hide the filesystem are not supported by
   this dump.
3. Use Rev 1 as the decompilation reference where that public work applies.
4. Add Rev 2, then PlayStation the Best. Best is a later rebuild: some
   files move, and the executable is `SLPM_86.053`.

Genteiban (`SLPS-00064`) and PSone Books (`SLPM-87300`) are known releases.
Their identities will be added when a player-supplied dump or a verified
public record is in hand. No Rev 3 dump is known.

## Local layout

Keep dumps in `source/<disc-id>/`. Each folder holds that release's `.cue`
and two `.bin` tracks. Optional zip archives go in `source/archives/`.
Git ignores everything under `source/` except `source/README.md`.

`python tools/check_sources.py` identifies every dump folder. The checker
reads the files and writes nothing back to the dump.
