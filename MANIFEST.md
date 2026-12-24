# Manifest

Native PC port of *Tokimeki Memorial: Forever with You*.

## Goal

Build a program that opens a legally owned dump of the PlayStation game,
runs the original game logic on PC, and reads player-facing text from
community translation dictionaries.

The first language is English. The same dictionary shape should later
carry Italian and other languages without rewriting the game.

## Why this exists

The original engine stores Shift-JIS in fixed banks, draws full-width
cells, and expects short Japanese lines. English patches that stay on the
PlayStation disc still have to fit those limits: short lines, original
line structure, and shared bank space. A later language hits the same
wall.

This port keeps the game and moves the words out of that wall.

## What stays

- Original game logic: calendar, stats, events, minigames, endings
- Branch and choice structure
- Dynamic insertions such as player and character names
- Speaker labels and other text the engine draws itself
- Scene waits that belong to the script, not to visual wrapping

## What changes

- Text is looked up by stable unit ID from a dictionary
- Lines may be longer than the Japanese original
- The renderer wraps and pages for the PC text box
- Fonts can draw Latin letters and later accented characters
- Language packs can be added or replaced without rebuilding the disc

## Disc policy

The player supplies the dump. This repository stores hashes and tools,
not game data.

First fully supported dump: Japan Rev 4, `SLPS-00065`, header
`SLPS00065VER143`.

Other known dumps are detected first, then supported: Rev 1, Rev 2,
Genteiban, PlayStation the Best, and PSone Books. No Rev 3 dump is known.

## Starting point

Transpose the original game. Do not rebuild it from scratch.

The sibling research project already maps the Rev 4 disc, extracts
dialogue, and catalogues translation units. That work is the evidence
base.

Public decompilations and English patches are credited references. They
are useful where their licence and disc target fit. They do not replace
Rev 4 support or a free dictionary layer.

## First proof

1. Identify a Rev 4 dump from a player-supplied cue or track.
2. Resolve one dialogue unit by ID.
3. Show the Japanese fallback from the dump.
4. Replace that unit from an English dictionary entry that is longer than
   the original, keep the next branch correct, and leave the dump
   unchanged.

## Out of scope

- Shipping or hosting game data
- Remaining a PlayStation disc patch
- Rewriting the dating-sim rules as a new game
- Treating one built-in English pack as the only language
