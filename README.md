# Tokimeki Memorial: Forever with You — Native

Native PC port of the PlayStation game *Tokimeki Memorial: Forever with You*.

You supply a dump of a copy you already own. The program keeps the original
game logic — dates, stats, branches, choices, name insertion, and scene
flow — and lifts the PlayStation text limits so community translation
dictionaries can be swapped in. English is first. The same dictionary
shape should later carry Italian and other languages without rewriting
the game.

This repository stores tools, hashes, and project rules. It does not ship
disc images, extracted files, BIOS files, or Japanese script dumps.

Read [MANIFEST.md](MANIFEST.md) for the goals, [plan.md](plan.md) for the
living phases through a full player-facing PC build, [docs/README.md](docs/README.md)
for how the Rev 4 game is put together, and [AGENTS.md](AGENTS.md) for
the working rules.

## Why this exists

The original engine stores Shift-JIS in fixed banks, draws full-width
cells, and expects short Japanese lines. English patches that stay on the
PlayStation disc still have to fit those limits. A later language hits
the same wall.

This port keeps the game and moves the words out of that wall. Japanese
from the dump is the fallback when a unit has no translation.

## Current state

The native host can open a local Rev 4 dump, load the English
dictionary, boot the original executable path, and reach the title
screen, name entry, and opening narration. It can also play the first
Shiori encounter and draw dialogue and hub screens from dump art.
It can also play dump CD-DA, XA voice, sequenced music, sound effects,
and opening movies. The hub starts on 95-04-04, runs dump daily
commands, and shows dictionary-backed prompts. On 95-06-03 it starts
the sports-day menu. `--scene` now walks the
dump GEKO conversation tables for that first encounter. `--minigame`
lists dump minigames and can open the sports-day menu and TACO overlay
labels. `--minigame twinbee` plays the TwinBee time attack from `TT.EXN`, and
`--minigame fortune` reads compatibility with a girl. `--minigame goldfish`
plays goldfish scooping and `--minigame shooting` the shooting gallery. `--minigame rpg-battle`
fights an `RPG_BAT.EXN` battle. `--minigame practice-match`
runs the five club matches from `RENSYU.EXN`.
`--minigame sports-day --choice 0` runs the spoon-relay loop,
`--choice 1` runs the scavenger intro, borrow walk, return stretch, results, and aftermath, `--choice 2 --event 0`
runs the three-legged loop, and `--choice 2 --event 1` runs ball
rolling. `--minigame practice-match --club baseball` finishes a club
match and pays the dump rewards. `--minigame folk-dance --girls 0,1,2`
runs the folk dance. Add `--load N` to use a save's stats
and girls, and `--save N` to keep the result. Longer English wraps and
pages in a PC text box. Unknown dumps are refused. The dump stays
unchanged. Other minigame loops are not Confirmed yet. See [plan.md](plan.md)
for the later phases.

- known dump identities in [`data/discs.json`](data/discs.json)
- a checker that identifies dumps kept in `source/`
- a reader that opens a dump and prints one named file
- a lookup that resolves one dialogue unit by ID
- English scene, boot, hub, speaker, and minigame entries in `translations/en-GB/`
- a host that boots Rev 4, plays a dump-backed conversation, draws dump
  graphics, plays dump audio and movies, runs the daily hub, and opens
  dump minigame menus

The first fully supported dump is Japan Rev 4 (`SLPS-00065`, `VER143`).
Other known dumps are detected first.

The first proof is: open a Rev 4 dump, resolve one dialogue unit by ID,
show the Japanese fallback, then replace that unit from a longer English
dictionary entry without changing the dump. The host now shows that
replaced unit.

## Check a dump

Keep dumps in `source/`, one folder per release. See
[`source/README.md`](source/README.md).

```powershell
python tools/check_sources.py
python tools/check_disc.py "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
python tools/read_disc_file.py "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" SYSTEM.CNF --text
python tools/lookup_unit.py "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" f15b7969b38797d9
```

## Run the host

```powershell
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --scene --given-name Alex
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --hub
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --hub --command rest --headless
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --minigame --headless
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --minigame sports-day --choice 0 --headless
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --minigame sports-day --choice 1 --headless
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --minigame sports-day --choice 2 --event 0 --headless
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --minigame sports-day --choice 2 --event 1 --headless
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --boot
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --movie
python runtime/host.py --dump "source/japan-rev4/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue" --cdda
```

The first command still shows the Phase 3 proof unit. `--scene` plays
the first Shiori encounter from dump GEKO tables and
`translations/en-GB/`, draws dump street art, the Shiori bust, and UI
tiles, and plays dump `FUJI_VOL` music. `--hub` starts the daily loop
on 95-04-04 with dump stats and art. Pass `--command rest` or another
dump command to advance a day. `--minigame` lists dump minigames;
`--minigame sports-day` opens the sports-festival event menu from
`TAIIKU/TAI_TX.BIN`. Pass `--choice 0` to run spoon relay. Pass
`--choice 1` to run the scavenger intro, borrow walk, return stretch, results, and aftermath from `TAIIKU.EXN`. Pass
`--choice 2 --event 0` to run the three-legged loop. Pass
`--choice 2 --event 1` to run ball rolling, with `--partner N` to pick
the partner. Headless races
use `--mash 8` by default.
`--boot` loads `PSX.EXE` from the dump and
reaches the title screen. Game start then asks for a name and plays
the opening narration. `--movie` plays `KONAMIC3.STR`; pass `open` for
`OPENXA.STR`. `--cdda`, `--xa`, `--seq`, and `--sfx` play Track 2, XA
voice, sequenced music, and a sound effect. Pass `--dict` to choose
another language pack folder. Pass `--headless` to print without
opening a window. Pass `--choice 0` or `--choice 1` with `--headless`
to print one branch. Pass `--boot --start --surname Alex --given-name Smith`
with `--headless` to print the opening path.

After the opening, Start goes to the hub. Save there writes one of 15
slots in `saves/`, and Continue on the title loads one. The same works
from the command line: `--hub --surname Alex --given-name Smith --save 1`,
then `--hub --load 1`. Pass `--save-dir` to keep saves elsewhere.

## Tests

```powershell
python -m unittest discover -s tools -p "test_*.py"
```

## Layout

| Path | Purpose |
|---|---|
| `MANIFEST.md` | Goals and first proof |
| `plan.md` | Phases, goals, and todos |
| `AGENTS.md` | Rules for working in this repo |
| `data/discs.json` | Public dump identities |
| `data/scenes/` | Mapped scene IDs kept as a comparison fixture |
| `tools/check_disc.py` | Identify a player-supplied dump |
| `tools/check_sources.py` | Identify every dump kept in `source/` |
| `tools/read_disc_file.py` | Read one named file from a dump |
| `tools/lookup_unit.py` | Resolve one dialogue unit by ID |
| `docs/` | Game map, dump identities, and evidence notes |
| `translations/` | Community dictionaries |
| `runtime/host.py` | Native host for a player-supplied dump |
| `runtime/boot.py` | Rev 4 boot, title, name entry, and opening |
| `runtime/gfx.py` | Dump graphics for dialogue and hub screens |
| `runtime/calendar.py` | Rev 4 calendar and day advance |
| `runtime/stats.py` | Rev 4 stats and daily command rows |
| `runtime/hub.py` | Daily hub loop and dictionary prompts |
| `runtime/event.py` | Dump conversation tables for the first encounter |
| `runtime/minigame.py` | Dump minigame catalogue and sports-day menu |
| `runtime/taiiku.py` | Rev 4 spoon, scavenger, and three-legged runs from `TAIIKU.EXN` |
| `runtime/tama.py` | Rev 4 ball rolling with a partner from `TAIIKU.EXN` |
| `runtime/sound.py` | Dump CD-DA, XA, SEQ, SFX, and movie playback |
| `source/` | Local dumps, never committed |
