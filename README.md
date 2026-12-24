# Tokimeki Memorial: Forever with You — Native

Native PC port of the PlayStation game. You supply a dump of a copy you
own. This repository contains tools and project rules, not game data.

Read [MANIFEST.md](MANIFEST.md) for the goals and [AGENTS.md](AGENTS.md)
for the working rules.

## Current state

Foundations only:

- known dump identities in [`data/discs.json`](data/discs.json)
- a checker that identifies a dump you already have
- empty folders for the runtime and the English dictionary

The runtime itself is not here yet.

## Check a dump

Put your own `.cue` and `.bin` files in `disc/`, or pass a path:

```powershell
python tools/check_disc.py "disc/Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
```

The Rev 4 dump already used by the sibling research project can be checked
in place:

```powershell
python tools/check_disc.py "..\Tokimeki Memorial Forever with You\Tokimeki Memorial - Forever with You (Japan) (Rev 4).cue"
```

## Tests

```powershell
python -m unittest discover -s tools -p "test_*.py"
```

## Layout

| Path | Purpose |
|---|---|
| `MANIFEST.md` | Goals and first proof |
| `AGENTS.md` | Rules for working in this repo |
| `data/discs.json` | Public dump identities |
| `tools/check_disc.py` | Identify a player-supplied dump |
| `docs/` | Disc notes and architecture |
| `translations/` | Community dictionaries |
| `runtime/` | Native program, once it exists |
| `disc/` | Local dumps, never committed |
