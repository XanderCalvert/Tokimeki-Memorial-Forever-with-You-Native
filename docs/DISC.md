# Disc reader

Runtime: `tools/disc.py`, `tools/check_disc.py`, `tools/read_disc_file.py`.
Dump identities: [DISCS.md](DISCS.md). Index: [README.md](README.md).

## Original layout

Confirmed on the local Rev 4 dump: Track 1 is MODE2/2352. The ISO9660
primary volume descriptor sits at LBA 16. A strict directory walk
desyncs on non-conformant records. A resyncing walk finds the files.

Form 1 user data is 2048 bytes. Form 2 user data is 2324 bytes and
carries XA audio and STR movie sectors.

`SYSTEM.CNF` is at LBA 23, 63 bytes. It boots `PSX.EXE` at LBA 24.

Track 2 is CD-DA. `/CDROM/DADIR/TR02.DA` points at absolute LBA 298664,
Track 1 sector count plus the 150-sector pregap.

## Native path

The reader opens the cue, reads raw sectors, resyncs the directory, and
returns file bytes. It writes nothing back to the dump.

Unknown dumps are refused. Local dumps stay in `source/<disc-id>/`.

## Gaps

Rev 1, Rev 2, and PlayStation the Best are detected. Full play support
for those dumps waits until Rev 4 works.
