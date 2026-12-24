# Architecture

The native program has four layers.

## 1. Disc

Open a player-supplied cue/bin, identify the dump, and read files by the
method that dump needs. Rev 1 can use the ISO directory. Rev 2 and Rev 4
need sector mapping. Best is its own layout.

The dump stays unchanged.

## 2. Game

Run the original logic: overlays, events, calendar, stats, minigames, and
endings. PC code replaces hardware, not the dating-sim rules.

## 3. Script

Each dialogue unit keeps a stable ID. The sibling research catalogue
already uses a 16-hex ID derived from source path, offset, and raw bytes.

A unit is split into text and locked control segments. Translators edit
text. Control segments stay in place.

## 4. Dictionary and renderer

At runtime the game asks for a unit ID. The active dictionary answers. If
the unit is missing, the Japanese dump text is used.

The renderer draws UTF-8, wraps to the current box, and pages when the
box is full. PlayStation line width, pair fonts, and bank packing are not
part of this path.

## First proof

Open Rev 4, resolve one unit, show Japanese, then show a longer English
replacement and keep the following branch correct.
