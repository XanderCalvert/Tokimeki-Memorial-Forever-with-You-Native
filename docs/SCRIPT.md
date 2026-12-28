# Script and dictionary

Index: [README.md](README.md). Runtime: `runtime/script.py`,
`runtime/strings.py`, `runtime/scene.py`, `tools/lookup_unit.py`,
`translations/`.

## Unit IDs

Each dialogue unit keeps a stable ID: the first 16 hex digits of SHA-256
over `path|offset|` plus the raw bytes. Overlay, EXE, and minigame-bank
strings use the same shape.

Confirmed on the local Rev 4 dump: unit `f15b7969b38797d9` is
`SERIFU/GEKO.BIN` at `0x001c9c`.

## Controls

A unit splits into text and locked control segments. Translators edit
words. The branch machine stays.

| Opcode | Role |
|---|---|
| `0x50` | Insert the player name |
| `0x20` | Line break in some banks |
| `0x71` | Choice separator |

Some GEKO units begin with PS1 RAM pointers, then the spoken line. A
leading `0x50` that belongs to a pointer is not a name insert.

## Dictionary

`translations/en-GB/` holds schema v2 entries. Missing units fall back
to Japanese from the dump. English may be longer than the Japanese.
The renderer wraps and pages for the PC text box. PlayStation line
width, bank size, and ASCII-only fonts are not part of this path.

See [translations/README.md](../translations/README.md).

## Gaps

Phase 15 still needs a dictionary-folder checker. Fallback, locked
controls, and longer English already work.
