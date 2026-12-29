# Plan

Living sequence for the native port. Goals stay in [MANIFEST.md](MANIFEST.md).
Rules stay in [AGENTS.md](AGENTS.md).

This document can grow or change when the work needs it. Point to a phase
by number, for example `Phase 2`. Each phase has a goal and todos. When a
phase is marked Done, add a proof of completion: one or two sentences
saying what that phase actually accomplished. Keep each todo small enough
to verify. Ship no game data. Leave the player's dump unchanged.

## End state

A player can download this program, supply a dump of a disc they own, add
a community dictionary if they want one, and play a PC version of
*Tokimeki Memorial: Forever with You*.

The original game logic stays. Text comes from the dictionary when a unit
is present, and from the Japanese dump when it is not. English is first.
Later languages use the same dictionary shape.

The download contains tools and the program. It does not contain disc
images, extracted files, BIOS files, or Japanese script dumps.

## Index

| Phase | Name | Status |
|---|---|---|
| 0 | Foundations | Done |
| 1 | Rev 4 disc access | Done |
| 2 | Dialogue unit lookup | Done |
| 3 | Dictionary replacement | Done |
| 4 | Native host | Done |
| 5 | Script and renderer | Done |
| 6 | Boot and first scene | Done |
| 7 | Graphics and portraits | Done |
| 8 | Audio and movies | Done |
| 9 | Calendar, stats, and hub | Done |
| 10 | Events and conversations | Done |
| 11 | Minigames | Done |
| 12 | Saves and name entry | Done |
| 13 | Endings | Waiting on Phase 10 |
| 14 | Full Rev 4 playthrough | Waiting on Phases 7 to 13 |
| 15 | Translator workflow | Can start after Phase 3 |
| 16 | Player package | Waiting on Phase 14 |
| 17 | Other dumps | After Rev 4 works |
| 18 | Later languages | After Phase 15 |

The first runtime proof is Phases 1 and 2. The full manifest proof adds
Phase 3. The player-facing build is Phase 16.

## Phase 0 — Foundations

**Status:** Done

**Goal:** A public repo that can identify a player-supplied dump and keep
game data out of git.

- [x] Record goals, rules, and architecture
- [x] Record known dump identities in `data/discs.json`
- [x] Identify a dump with `tools/check_disc.py`
- [x] Keep local dumps in `source/<disc-id>/` and ignore them in git
- [x] Identify every local dump with `tools/check_sources.py`
- [x] Publish the public GitHub repository

**Proof of completion:** The public repo records dump identities and can
identify a player-supplied disc without storing game data. Local Rev 1,
Rev 2, Rev 4, and PlayStation the Best dumps match those identities.

## Phase 1 — Rev 4 disc access

**Status:** Done

**Goal:** Open the Rev 4 dump and read a named file from it without
changing the dump.

Confirmed on the local Rev 4 dump: Track 1 has an ISO9660 primary volume
descriptor. A strict directory walk desyncs. A resyncing walk finds the
files. `SYSTEM.CNF` is at LBA 23, 63 bytes. Earlier notes that Rev 4 hides
the filesystem are not supported by this dump.

- [x] Open the Rev 4 cue/bin in `source/japan-rev4/`
- [x] Read MODE2/2352 sectors from Track 1
- [x] Determine how this dump locates files
- [x] Read one named file, such as `SYSTEM.CNF`
- [x] Confirm the dump hashes are unchanged after the read
- [x] Keep any extracted output local and uncommitted
- [x] Add tests that do not require shipping game data

**Done when:** a command can open Rev 4, read one named file, and leave
the dump unchanged.

**Proof of completion:** `tools/read_disc_file.py` opens the local Rev 4
dump and reads `SYSTEM.CNF` from LBA 23. The dump hash stays the same
after the read.

## Phase 2 — Dialogue unit lookup

**Status:** Done

**Goal:** Resolve one dialogue unit by ID and show the Japanese fallback
from the dump.

This is the first runtime proof in `AGENTS.md`. A command-line lookup is
enough. A full game window is not required yet.

Confirmed on the local Rev 4 dump: unit `f15b7969b38797d9` is
`SERIFU/GEKO.BIN` at `0x001c9c`. The ID matches the sibling catalogue.
Lookup prints Japanese from the dump, keeps the `0x71` control locked,
and leaves the dump unchanged. No dictionary entry is required.

- [x] Choose one Rev 4 dialogue unit from the sibling catalogue
- [x] Resolve that unit by its stable ID
- [x] Split the unit into text and locked control segments
- [x] Print the Japanese fallback from the dump
- [x] Fall back to Japanese when no dictionary entry exists
- [x] Leave structural controls in place
- [x] Confirm the dump is unchanged
- [x] Add a test for the lookup and fallback path

**Done when:** one unit ID prints Japanese from the Rev 4 dump, with no
translation pack required.

**Proof of completion:** `tools/lookup_unit.py` resolves unit
`f15b7969b38797d9` from the Rev 4 dump and prints the Japanese fallback.
The `0x71` control stays locked, and the dump is unchanged.

## Phase 3 — Dictionary replacement

**Status:** Done

**Goal:** Replace that unit from an English dictionary entry that is
longer than the original, keep the next branch correct, and leave the
dump unchanged.

This completes the manifest first proof.

- [x] Define the `translations/en-GB/` unit schema
- [x] Add one English entry for the Phase 2 unit
- [x] Allow the English text to be longer than the Japanese
- [x] Keep name codes, speaker labels, and choice structure
- [x] Keep the following branch correct
- [x] Use Japanese when the English entry is missing
- [x] Leave the dump unchanged
- [x] Add a test for replacement, fallback, and unchanged dump

**Done when:** the same unit can show longer English from the dictionary,
the next branch still holds, and the dump is untouched.

**Proof of completion:** Unit `f15b7969b38797d9` now resolves to a longer
English dictionary entry. The `0x71` choice control stays locked, the
following unit `a8b506ab5b619a68` is unchanged, missing entries still
fall back to Japanese, and the dump is untouched.

## Phase 4 — Native host

**Status:** Done

**Goal:** Open a PC program that loads a player-supplied dump and the
active dictionary.

- [x] Create the `runtime/` program skeleton
- [x] Accept a dump path and a language pack path
- [x] Identify the dump before loading game data
- [x] Refuse unknown dumps with a clear error
- [x] Keep extracted or cached files out of git
- [x] Show the Phase 3 unit in a simple PC window
- [x] Document how to run the host against a local dump

**Done when:** the native program can open Rev 4, load a dictionary, and
show the proof unit.

**Proof of completion:** `runtime/host.py` identifies the local Rev 4
dump, loads `translations/en-GB/`, and shows proof unit
`f15b7969b38797d9` in a PC window. Unknown dumps are refused, and the
dump stays unchanged.

## Phase 5 — Script and renderer

**Status:** Done

**Goal:** Draw dictionary text on PC without PlayStation line, bank, or
font limits.

- [x] Look up player-facing text by unit ID at runtime
- [x] Keep control segments locked
- [x] Insert player and character names
- [x] Draw speaker labels and other engine text
- [x] Draw UTF-8 with a Latin-capable font
- [x] Wrap to the current text box
- [x] Page when the box is full
- [x] Keep scene waits that belong to the script
- [x] Do not force translations back into PlayStation line widths

**Done when:** a translated scene can show longer English, wrap, and page,
while names, speakers, and branches still work.

**Proof of completion:** `runtime/host.py --scene` plays the first Shiori
encounter from Rev 4 unit IDs. Longer English wraps and pages, `Alex` is
inserted at `0x50`, Shiori is the speaker, `0x71` still splits the
choice, both branches hold, and the dump is unchanged.

## Phase 6 — Boot and first scene

**Status:** Done

**Goal:** Start the original Rev 4 game on PC and reach a known first
scene.

Confirmed on the local Rev 4 dump: `SYSTEM.CNF` boots `PSX.EXE`. The
executable is a `PS-X EXE` at LBA 24. Name-entry prompts and the opening
narration live in `CDROM/EXEDIR/NAME_ENT.EXN`. The memory-card check
string lives in `PSX.EXE`. Title menu text bytes were not found; the
title screen itself is confirmed visually, and the host uses Game start
and Options as PC labels for that first interactive screen.

PC code reads the dump, maps the executable into a RAM image, and follows
the original path: title, Game start, name entry, opening narration. The
`0x50` opcode in the opening inserts the full name. Original MIPS is not
executed yet. Opening movies play from the dump in Phase 8. The original
kana grid is replaced by the keyboard in Phase 12.

- [x] Load the Rev 4 executable from the dump
- [x] Replace PlayStation boot and disc I/O with PC code
- [x] Reach the opening and the first interactive screen
- [x] Keep original scene flow
- [x] Read any player-facing text in that path through the dictionary layer
- [x] Verify the path against the dump, not against a remake script

**Done when:** the native program can boot Rev 4 and reach a known first
scene with dictionary-backed text.

**Proof of completion:** `runtime/host.py --boot` loads Rev 4 `PSX.EXE`
from the dump, maps it at `0x80041000`, and reaches the title screen.
Game start shows dictionary-backed name-entry prompts, the opening
narration inserts the player name at `0x50`, missing entries fall back
to Japanese, and the dump stays unchanged.

## Phase 7 — Graphics and portraits

**Status:** Done

**Goal:** Draw the original visual assets from the player's dump.

Confirmed on the local Rev 4 dump: dialogue uses `BS/D_01_49.BS` and
`BUSTUP/HU01.BIN`. Hub and dialogue UI use `FUKUTEST/MAINROM.NBN`,
`FUKUTEST/EXAMINE.NBN`, and palettes in `PSX.EXE`. `BS/X_02_07.BS` is
the day view of the hub bedroom window. Night lighting for that window
was not found as a dump still.

- [x] Load backgrounds, portraits, sprites, and UI art from the dump
- [x] Keep original scene composition
- [x] Leave the dump unchanged
- [x] Do not commit extracted graphics

**Done when:** dialogue and hub screens show the original art from the
player's dump.

**Proof of completion:** `runtime/host.py --scene` draws the first
Shiori encounter from dump street art, the HU01 bust, mint checker, and
date glyphs. `--hub` draws the first hub from dump checker, stats,
command-style icons, and the day bedroom window. The dump stays
unchanged. Extracted graphics are not committed. Night hub lighting is
not Confirmed.

## Phase 8 — Audio and movies

**Status:** Done

**Goal:** Play the original music, voice, sound effects, and movies from
the dump.

Confirmed on the local Rev 4 dump: Track 2 is CD-DA. `/CDROM/XA_G/*.XA`
files are Form 2 XA. `.VH` banks start with `pBAV`. `.SEQ` files keep
an 80-byte Konami prefix, then a Sony `pQES` header. `/KONAMIC3.STR`
and `/OPENXA.STR` are STR movies with MDEC video and XA audio.

- [x] Play CD-DA from Track 2
- [x] Play XA voice from Track 1
- [x] Play sound effects and sequenced music
- [x] Play opening and other movies
- [x] Keep audio timing tied to the original scenes

**Done when:** a known scene can show its original picture, text, and
sound from the dump.

**Proof of completion:** `runtime/host.py --scene` draws the first
Shiori encounter and plays dump `FUJI_VOL` music. `PSX.EXE` character
slot 0 points at `FUJISAKI.XA` and `FUJI_VOL`. `--cdda`, `--xa`,
`--seq`, `--sfx`, and `--movie` play Track 2, one XA clip, sequenced
music, a COM_MIX effect, and the opening STR movies. The dump stays
unchanged. The first-encounter voice clip ID is not Confirmed.

## Phase 9 — Calendar, stats, and hub

**Status:** Done

**Goal:** Run the original dating-sim loop: dates, stats, and the daily
hub.

Confirmed on the local Rev 4 dump: new-game init writes 95-04-04,
weekday 1, and the start stats 100/40/40/40/40/32/60/5/0. Day advance
uses 31/30-day months and a 1996 leap February. Daily commands read
9-byte rows at `0x800B67B0`. Displayed stats are the high half of a
32-bit value. Hub prompts and stat labels come from `PSX.EXE`.

- [x] Keep the original calendar
- [x] Keep stats and their original effects
- [x] Run the hub and daily command flow
- [x] Keep original branches and checks
- [x] Show hub text through the dictionary layer

**Done when:** a player can start a Rev 4 game, advance days, and see
stats change as the original game does.

**Proof of completion:** `runtime/host.py --hub` starts Rev 4 on
95-04-04 with the dump start stats. `--command rest` advances to
95-04-05 and applies the dump rest row, so condition rises and trivia,
looks, and guts fall. Hub prompts and stat labels use the dictionary,
with Japanese fallback. The dump stays unchanged. Saturday holiday
hub, the Monday date-plate glyph, starting club index, and birthday
biorhythm are not Confirmed. April 4–12 scripted scenes stay in
Phase 10.

## Phase 10 — Events and conversations

**Status:** Done

**Goal:** Run original events and conversations, including choices.

Confirmed on the local Rev 4 dump: `GEKO.EXN` writes the GEKO outer
table at `0x801996B8`. Inner tables point at the first Shiori encounter
records. The speaker label lives in `PSX.EXE`.

- [x] Load event and overlay data from the dump
- [x] Keep conversation branch and choice structure
- [x] Keep dynamic insertions such as names
- [x] Keep speaker labels
- [x] Verify one known conversation against the dump

**Done when:** a known event can be played through with correct choices
and following scenes.

**Proof of completion:** `runtime/host.py --scene` walks dump GEKO
tables for the first Shiori encounter, keeps the `0x71` choice and both
following branches, inserts the given name at `0x50`, and draws the
speaker label from the dictionary with Japanese fallback. The dump
stays unchanged. `EVENT/*.BIN` bytecode, the April 4–12 opening
stretch, and a hub-to-event handoff are not Confirmed. The group order
for this encounter is Highly likely.

## Phase 11 — Minigames

**Status:** Done

**Goal:** Run the original minigames with the original rules.

Confirmed on the local Rev 4 dump: overlays load at `0x80132000`.
`TAIIKU.EXN` reads sports-day text from `TAI_TX` at `0x8018F000`,
reads the sports stat at `0x800E625E`, and runs the scavenger mash
loop with pad trigger bit `0x20`. Spoon relay loads `SPOON.BIN` from
LBA `0xB8B7`, uses the same sports gain table, and steers with held
pad masks `0x5` and `0xA`. Three-legged race loads `NININ.BIN` from
LBA `0xB7C7`, uses sports thresholds 180/100/65/30 for step interval
and vmax, and reads pad trigger masks `0x5` and `0xA`. Ball rolling
loads `TAMA.BIN` from LBA `0xBA1E`, walks with held d-pad mask
`0xF000`, and mashes pad trigger `0x20`. The scavenger borrow walk
uses EXE d-pad steps on `0x8012EBC6`/`0x8012EBCA`, classifies pickup
slots from player X/Y, and accepts pad trigger `0x20` after 41 frames.
The scavenger intro at overlay `0x2710` waits on EXE fade
`0x800862D0` and 91 frames, then mashes until scroll 320. Borrow
auto-scroll adds `0x18000` until 640. The return stretch at `0x2F00`
mashes until scroll 1025 and the dump finish check. Results at
`0x3104` write girl fields `0x1C2` and `0x1BE`, then aftermath
`0x1494` leaves the scavenger. Sports-day text is in `TAIIKU/TAI_TX.BIN`,
practice-match text is in `SHIAI/SIAI_TX.BIN`, TwinBee instructions
are in `BUNKA/TWINBEE.BIN`, and `TACO.EXN` holds GAME START, SCORES,
and GAME OVER. Sports-day choices use `0x71`. The fortune loop is in
`BUNKASAI.EXN`. Goldfish scooping and the shooting gallery run from `EN_NICHI.EXN`.
RPG battles run from `RPG_BAT.EXN`. TACO runs from `TACO.EXN`.
Practice matches load `RENSYU.EXN`. Sports day starts from
`CALROM.NBN` day type 4.

- [x] Identify minigame entry points from the dump
- [x] Keep minigame text on the dictionary path
- [x] Play the sports-day menus from dump text
- [x] Transpose the spoon-relay loop
- [x] Transpose the scavenger intro, borrow walk, and return stretch
- [x] Transpose the three-legged loop
- [x] Transpose ball rolling with its partners, rivals, and results
- [x] Transpose the scavenger `0x3104` results loop and `0x1494` aftermath
- [x] Transpose the spoon-relay ball: slide, balance, drop, and pick-up
- [x] Pay sports-day placings and keep them in a save
- [x] Start sports day from its calendar day in the hub
- [x] Identify the practice-match overlay from the dump
- [x] Transpose the five club practice-match loops
- [x] Transpose the folk-dance loop
- [x] Transpose the TwinBee loop
- [x] Transpose the fortune loop
- [x] Transpose the goldfish loop
- [x] Transpose the shooting-gallery loop
- [x] Transpose the RPG battle loop
- [x] Transpose the TACO loop
- [x] Verify each finished minigame against dump and runtime behaviour

**Done when:** every original minigame can be started and finished on PC.

**Proof of completion:** `runtime/host.py --minigame` lists dump minigames.
`--minigame sports-day` opens the sports-festival menu from dump
text, keeps the `0x71` choices, and uses the dictionary with Japanese
fallback. `--choice 0` runs the spoon-relay loop, `--choice 1`
runs the scavenger intro, borrow walk, return stretch, `0x3104`
results, and `0x1494` aftermath, `--choice 2 --event 0` runs the
three-legged loop, and `--choice 2 --event 1` runs ball rolling
from `TAIIKU.EXN`; those four finish, pay the dump's placing rewards,
and can read and update a save with `--load` and `--save`. The hub
starts that sports-day menu on 95-06-03, 96-06-01, and 97-06-07.
`--minigame practice-match --club` runs each of the five club matches
from `RENSYU.EXN`, finishes, and pays the dump rewards.
`--minigame folk-dance --girls 0,1,2` runs the `TAIIKU.EXN` folk dance
through its three partners and pays their reward. `--minigame twinbee`
runs the `TT.EXN` time attack until the four bosses fall or the lives
run out. `--minigame fortune` pairs the player with a girl and reports
the `BUNKASAI.EXN` compatibility. `--minigame goldfish` scoops fish
from `EN_NICHI.EXN` until the scoop tears. `--minigame shooting` fires
five shots and plays the partner's `DATE.EXN` reaction. `--minigame
rpg-battle --choice 1` to `7` fights each `RPG_BAT.EXN` battle to a win
or a loss. `--minigame taco` runs the three `TACO.EXN` stages and bosses
and tallies the score. `tools/test_minigame.py` starts and finishes each
of these against the local dump. The dump stays unchanged. CPU fall frames use a host RNG seed in place of BIOS `rand`,
so exact CPU stumble timing is Possible rather than Confirmed.
Fade-timer frame counts assume one host frame per EXE clock tick,
which is Highly likely. Aftermath helper duration and the
CD-ready frame are not Confirmed. Remaining minigame gaps are listed in
[docs/MINIGAMES.md](docs/MINIGAMES.md#gaps).

## Phase 12 — Saves and name entry

**Status:** Done

**Goal:** Let a player enter a name, save, and continue on PC.

Confirmed on the local Rev 4 dump: `NAME_ENT.EXN` collects surname,
given name, nickname, birthday, and blood type, and sets Shiori's
starting fields from both blood types. The original keeps 15 save slots.
Details are in `docs/SAVES.md`.

Decision: original memory-card images are left aside. Their layout is
recorded for a later importer.

- [x] Keep original name-entry flow
- [x] Store PC saves outside the dump
- [x] Load a saved game back to the same date and stats
- [x] Do not commit saves
- [x] Decide whether original memory-card images are imported or left aside

**Done when:** a player can name the protagonist, save, quit, and continue.

**Proof of completion:** `runtime/host.py --boot` goes from name entry
through the opening to the hub, where Save writes one of 15 slots.
Continue on the title, or `--hub --load`, returns to the same date,
stats, and names in a new session. The dump stays unchanged. The other
girls' starting adjustments and one special name are not decoded or
applied yet.

## Phase 13 — Endings

**Status:** Waiting on Phase 10

**Goal:** Reach the original endings from original conditions.

- [ ] Keep ending conditions and scene flow
- [ ] Play ending text through the dictionary layer
- [ ] Play ending movies and audio from the dump
- [ ] Verify at least one ending path against original behaviour

**Done when:** a Rev 4 playthrough can reach an original ending on PC.

## Phase 14 — Full Rev 4 playthrough

**Status:** Waiting on Phases 7 to 13

**Goal:** Play Rev 4 from boot to an ending on PC with the original logic.

- [ ] Start every minigame from its original caller and close the gaps in
  [docs/MINIGAMES.md](docs/MINIGAMES.md#gaps)
- [ ] Complete a Japanese playthrough from the dump alone
- [ ] Complete a playthrough with an English dictionary
- [ ] Confirm missing dictionary units fall back to Japanese
- [ ] Confirm the dump stays unchanged
- [ ] Record remaining gaps as later phases or todos

**Done when:** Rev 4 can be played on PC from a player-supplied dump.

## Phase 15 — Translator workflow

**Status:** Can start after Phase 3

**Goal:** Let a community translator build or swap a dictionary without
rebuilding the disc.

- [ ] Document the dictionary schema
- [ ] Keep Japanese fallback when a unit is missing
- [ ] Keep control segments locked
- [ ] Allow a longer translation than the original
- [ ] Provide a checker for a dictionary folder
- [ ] Keep game dumps and extracted Japanese banks out of `translations/`

**Done when:** a translator can add or replace a language pack and load it
in the native program.

## Phase 16 — Player package

**Status:** Waiting on Phase 14

**Goal:** Anyone can download the program, supply a dump and optional
dictionary, and play.

- [ ] Build a Windows package that ships no game data
- [ ] Ask for a dump path on first run
- [ ] Identify and accept a supported dump
- [ ] Load Japanese by default, or a chosen dictionary
- [ ] Document install, dump setup, dictionary setup, and saves
- [ ] Keep BIOS files and disc images out of the download
- [ ] Credit prior open-source work that the build actually uses

**Done when:** a new player can download the program, point it at their
dump and a dictionary, and play.

## Phase 17 — Other dumps

**Status:** After Rev 4 works

**Goal:** Detect every known dump, then add full support in this order.

- [ ] Keep detecting Rev 1, Rev 2, and PlayStation the Best
- [ ] Add Rev 1 support
- [ ] Add Rev 2 support
- [ ] Add PlayStation the Best support
- [ ] Add Genteiban and PSone Books identities when a dump or verified
      public record is in hand
- [ ] Leave unknown dumps refused

No Rev 3 dump is known.

**Done when:** each supported dump can be identified and played through
the same dictionary path.

## Phase 18 — Later languages

**Status:** After Phase 15

**Goal:** Carry Italian and other languages on the same dictionary shape.

- [ ] Load a non-English pack by the same unit IDs
- [ ] Draw accented characters
- [ ] Keep fallback to Japanese
- [ ] Document how to add a language folder

**Done when:** a second language pack can be swapped in without rewriting
the game.

## Out of scope

- Shipping or hosting game data
- Remaining a PlayStation disc patch
- Rewriting the dating-sim rules as a new game
- Treating one built-in English pack as the only language

## Evidence

Prefer the player's dump and runtime behaviour. Mark findings as
Confirmed, Highly likely, Possible, or Speculation.

The sibling folder `../Tokimeki Memorial Forever with You` is the Rev 4
evidence base. Do not copy its extracted files into this repository.

[docs/README.md](docs/README.md) is the map of dump findings and the
runtime file that transposes each piece.
