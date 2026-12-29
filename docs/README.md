# Documentation

This folder records how the Rev 4 game is put together, and which native
file transposes each piece. It is a map for later builders. Game text,
art, and audio stay on the player's dump.

Start with [EVIDENCE.md](EVIDENCE.md), then follow the game path:

1. [DISCS.md](DISCS.md) — dump identities and Track 1 layout
2. [DISC.md](DISC.md) — how the native reader opens a cue/bin
3. [BOOT.md](BOOT.md) — `SYSTEM.CNF`, `PSX.EXE`, title, name entry
   and [SAVES.md](SAVES.md) — names, starting fields, save slots
4. [SCRIPT.md](SCRIPT.md) — unit IDs, controls, dictionary fallback
5. [GRAPHICS.md](GRAPHICS.md) — dump art for dialogue and the hub
6. [AUDIO.md](AUDIO.md) — CD-DA, XA, SEQ, SFX, and STR movies
7. [CALENDAR.md](CALENDAR.md) — dates, stats, and the daily hub
8. [EVENTS.md](EVENTS.md) — conversation tables and the first encounter
9. [MINIGAMES.md](MINIGAMES.md) — catalogue, text banks, and the practice-match, festival, and shooter loops
10. [SPORTS_DAY.md](SPORTS_DAY.md) — `TAIIKU.EXN` loops already on PC

[ARCHITECTURE.md](ARCHITECTURE.md) is the short layer view.
[PRIOR_WORK.md](PRIOR_WORK.md) credits earlier public work.

Each page names the runtime file that currently carries that logic.
When a finding changes, update the page and the runtime docstring
together.
