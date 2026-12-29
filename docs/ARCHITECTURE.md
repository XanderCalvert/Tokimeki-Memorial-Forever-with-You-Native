# Architecture

Index: [README.md](README.md).

The native program has four layers. Detail lives on the linked pages.

## 1. Disc

Open a player-supplied cue/bin, identify the dump, and read files from
Track 1. See [DISC.md](DISC.md) and [DISCS.md](DISCS.md).

## 2. Game

Run the original logic: overlays, events, calendar, stats, minigames,
and endings. PC code supplies the host hardware and keeps the dating-sim
rules.

- Boot: [BOOT.md](BOOT.md)
- Calendar and hub: [CALENDAR.md](CALENDAR.md)
- Events: [EVENTS.md](EVENTS.md)
- Minigames: [MINIGAMES.md](MINIGAMES.md)

## 3. Script

Each dialogue unit keeps a stable ID. Text is editable. Control
segments stay locked. See [SCRIPT.md](SCRIPT.md).

## 4. Dictionary and renderer

The active dictionary answers by unit ID. Missing units fall back to
Japanese from the dump. The renderer draws UTF-8, wraps, and pages.
PlayStation line limits are not part of this path.

Graphics and audio still come from the dump:
[GRAPHICS.md](GRAPHICS.md), [AUDIO.md](AUDIO.md).

## First proof

Open Rev 4, resolve one unit, show Japanese, then show a longer English
replacement and keep the following branch correct. The host shows that
replaced unit.

Evidence marks: [EVIDENCE.md](EVIDENCE.md).
