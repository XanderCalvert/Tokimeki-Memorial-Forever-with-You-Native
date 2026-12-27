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
plays a conversation by unit ID. Unknown dumps are refused.

Confirmed on the local Rev 4 dump: `--scene` reads `EXEDIR/GEKO.EXN`
and `SERIFU/GEKO.BIN`. The overlay writes the outer dialogue table at
`0x801996B8`. Inner tables hold record pointers into GEKO units. The
first Shiori encounter walks those dump groups, keeps the `0x71` choice
and both following branches, and inserts the given name at `0x50`. The
speaker label comes from `PSX.EXE` and uses the dictionary, with
Japanese fallback. `EVENT/*.BIN` bytecode is not Confirmed. The group
order for this encounter is Highly likely.

Confirmed on the local Rev 4 dump: some GEKO units begin with PS1 RAM
pointers, then the spoken line. The `0x50` opcode inserts the given
name. A leading `0x50` that belongs to a pointer is not a name insert.
The `0x71` byte still splits a choice. Speaker labels are engine text.

The renderer draws UTF-8 with a Latin-capable font, wraps to the current
box, and pages when the box is full. PlayStation line width, pair fonts,
and bank packing are not part of this path. Script waits stay: the
player advances a page, then the next unit.

Boot strings that are not SERIFU units use the same 16-hex ID shape,
hashed from dump path, offset, and raw bytes. Confirmed on the local
Rev 4 dump: `runtime/host.py --boot` reads `SYSTEM.CNF`, loads
`PSX.EXE`, maps the payload at the header `t_addr`, and reaches the
title screen. Game start follows the original path into name-entry
prompts and the opening narration in `NAME_ENT.EXN`. The opening `0x50`
inserts the full name. Missing dictionary entries fall back to Japanese.

Title menu wording was not found as dump text. The host shows Game start
and Options as PC labels for that screen. Opening movie files play
from the dump. Original MIPS is not executed yet.

Confirmed on the local Rev 4 dump: `--scene` draws `BS/D_01_49.BS`,
`BUSTUP/HU01.BIN`, the mint checker from `FUKUTEST/MAINROM.NBN`, and
date glyphs from `FUKUTEST/EXAMINE.NBN`. `--hub` draws the same UI
sheets plus the day bedroom still `BS/X_02_07.BS`. Palettes come from
`PSX.EXE`. Night lighting for the hub bedroom is not Confirmed. Exact
MIPS placement is not Confirmed. The dump stays unchanged.

Confirmed on the local Rev 4 dump: `--hub` starts on 95-04-04 with
weekday 1 and the dump start stats. Day advance follows the original
month lengths, including February 1996. Daily commands read dump
9-byte rows and keep 32-bit stat values. Displayed stats are the high
halfword. Hub prompts and stat labels use the same dictionary ID shape
as other overlay strings. Missing entries fall back to Japanese. The
Monday date-plate glyph was not found on the EXAMINE weekday row.
Starting club index and birthday biorhythm are not Confirmed.
Saturday holiday hub is Highly likely from the date-plate weekday
colours.

Confirmed on the local Rev 4 dump: Track 2 is CD-DA. XA voice files in
`/CDROM/XA_G/` are Form 2. VAB banks use `pBAV`, and SEQ files use a
Konami prefix plus `pQES`. STR movies keep MDEC video and XA audio.
`--scene` plays `FUJI_VOL` with the dump picture and dictionary text.
Confirmed on the local Rev 4 dump: `PSX.EXE` character slot 0 points
at `FUJISAKI.XA` and `FUJI_VOL`. XA clip boundaries follow the sector
file number. The first-encounter voice clip ID is not Confirmed.
Decoded audio and video are not committed.

Confirmed on the local Rev 4 dump: sports-day text lives in
`TAIIKU/TAI_TX.BIN`. The event menus use the `0x71` separator for
spoon relay, scavenger hunt, three-legged race, and ball rolling.
Those sports-day minigames also print a pad-only warning. Club
practice-match text lives in `SHIAI/SIAI_TX.BIN` and names baseball,
soccer, tennis, swimming, and basketball days plus opponent schools.
TwinBee instructions live in `BUNKA/TWINBEE.BIN`: four bosses, D-pad,
square shot, cross missile, and a ground-speed gauge. `TACO.EXN`
holds GAME START, SCORES, and GAME OVER. `--minigame` loads that
catalogue and those text banks through the dictionary path, with
Japanese fallback. Confirmed on the local Rev 4 dump: overlays load
at `0x80132000`, and `TAIIKU.EXN` runs the scavenger mash loop with
sports-scaled gain, pad trigger bit `0x20`, and the dump CPU tables.
Spoon relay loads `SPOON.BIN` from LBA `0xB8B7` and uses the same
gain table, with held-pad masks `0x5` and `0xA` for steering.
Three-legged race loads `NININ.BIN` from LBA `0xB7C7`, scales step
interval and vmax from the sports stat, and reads pad trigger masks
`0x5` and `0xA` for the alternating steps. Ball rolling loads
`TAMA.BIN` from LBA `0xBA1E`, walks sprite 96 with held d-pad mask
`0xF000`, and mashes pad trigger `0x20` when proximity
`abs(dx) + (abs(dy) >> 2) <= 32` succeeds. Sports 40 uses vmax
`0x10000`. The course finishes when world state 6 sees halved
distance high `>= 256`. `--minigame sports-day --choice 0` plays
spoon relay, `--choice 1` plays the scavenger intro, borrow walk, and
return stretch, `--choice 2 --event 0` plays three-legged, and
`--choice 2 --event 1` plays ball rolling. Overlay mapping for
BUNKASAI and EN_NICHI is Highly likely from the dump directory names.
Practice match overlay identity is not Confirmed. The scavenger
intro waits on EXE fade `0x800862D0` and 91 frames, then mashes until
scroll 320. Borrow auto-scroll adds `0x18000` until 640, then uses
dump EXE steps, pickup slots, and pad trigger `0x20`. The return
stretch mashes until scroll 1025 and the dump finish check, then
waits on EXE fade `0x80086250`. Partner balls, the scavenger `0x3104`
results loop, match, shooter, folk dance, fortune, goldfish,
shooting-gallery, and RPG battle loops are not Confirmed. The dump
stays unchanged.

## First proof

Open Rev 4, resolve one unit, show Japanese, then show a longer English
replacement and keep the following branch correct. The host shows that
replaced unit.
