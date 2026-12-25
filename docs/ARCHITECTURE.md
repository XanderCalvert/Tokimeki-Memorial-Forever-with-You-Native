# Architecture

The native program has four layers.

## 1. Disc

Open a player-supplied cue/bin, identify the dump, and read files from
Track 1. Confirmed on the local Rev 1, Rev 2, Rev 4, and PlayStation the
Best dumps: each Track 1 has an ISO9660 primary volume descriptor.
Directory records can desync a strict walker, so the reader resyncs.
Best uses its own volume name and boot file.

The dump stays unchanged.

## 2. Game

Run the original logic: overlays, events, calendar, stats, minigames, and
endings. PC code replaces hardware, not the dating-sim rules.

## 3. Script

Each dialogue unit keeps a stable ID. The sibling research catalogue
already uses a 16-hex ID derived from source path, offset, and raw bytes.
Confirmed on the local Rev 4 dump: `tools/lookup_unit.py` rebuilds those
IDs from the dump and can resolve unit `f15b7969b38797d9`.

A unit is split into text and locked control segments. Translators edit
text. Control segments stay in place.

## 4. Dictionary and renderer

At runtime the game asks for a unit ID. The active dictionary answers. If
the unit is missing, the Japanese dump text is used. Confirmed on the
local Rev 4 dump: unit `f15b7969b38797d9` can be replaced from a longer
English dictionary entry while the `0x71` control and the following unit
stay in place.

The native host identifies the dump, loads a dictionary folder, and
shows that proof unit in a PC window. Unknown dumps are refused.

The renderer draws UTF-8, wraps to the current box, and pages when the
box is full. PlayStation line width, pair fonts, and bank packing are not
part of this path.

## First proof

Open Rev 4, resolve one unit, show Japanese, then show a longer English
replacement and keep the following branch correct. The host shows that
replaced unit.
