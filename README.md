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
living phases through a full player-facing PC build, and
[AGENTS.md](AGENTS.md) for the working rules.

## Why this exists

The original engine stores Shift-JIS in fixed banks, draws full-width
cells, and expects short Japanese lines. English patches that stay on the
PlayStation disc still have to fit those limits. A later language hits
the same wall.

This port keeps the game and moves the words out of that wall. Japanese
from the dump is the fallback when a unit has no translation.

## Current state

The native host can open a local Rev 4 dump, load the English proof
dictionary, and show one dialogue unit in a PC window. Unknown dumps are
refused. The dump stays unchanged. See [plan.md](plan.md) for the later
phases.

- known dump identities in [`data/discs.json`](data/discs.json)
- a checker that identifies dumps kept in `source/`
- a reader that opens a dump and prints one named file
- a lookup that resolves one dialogue unit by ID
- one English proof entry in `translations/en-GB/`
- a host that shows that proof unit from a player-supplied dump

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
```

The window shows the Phase 3 proof unit from `translations/en-GB/`. Pass
`--dict` to choose another language pack folder. Pass `--headless` to
print the same proof without opening a window.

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
| `tools/check_disc.py` | Identify a player-supplied dump |
| `tools/check_sources.py` | Identify every dump kept in `source/` |
| `tools/read_disc_file.py` | Read one named file from a dump |
| `tools/lookup_unit.py` | Resolve one dialogue unit by ID |
| `docs/` | Disc notes and architecture |
| `translations/` | Community dictionaries |
| `runtime/host.py` | Native host for a player-supplied dump |
| `source/` | Local dumps, never committed |
