# Agent rules

These rules apply to every session in this repository.

## Project

This is a native PC port of *Tokimeki Memorial: Forever with You*. The
player supplies a legally owned dump. The program keeps the original game
logic and lifts the PlayStation text limits so community translation
dictionaries can be swapped in.

Read `MANIFEST.md` before changing goals, disc support, or the translation
model. Follow `plan.md` for the current phase, goal, and todos.

## Legal

- Ship no game data: no disc images, extracted files, BIOS, screenshots of
  the game, or Japanese script dumps.
- Accept only dumps the player already owns and has ripped.
- Do not help obtain, locate, or download disc images.
- Credit prior open-source work and follow its licence when any of it is
  reused.

## Game logic and text

- Transpose the original game. Keep dates, stats, branches, choices, name
  insertion, and scene flow.
- Keep structural script controls. Translators edit words, not the branch
  machine.
- Dictionaries live outside the disc. Japanese from the dump is the
  fallback when a unit has no translation.
- Do not force translations back into PlayStation line widths, line
  counts, bank sizes, or ASCII-only fonts.
- Rev 4 (`SLPS-00065`, `VER143`) is the first fully supported dump. Detect
  other known dumps. Add full support for them after Rev 4 works.

## Evidence

- Mark findings as Confirmed, Highly likely, Possible, or Speculation.
- Prefer the player's dump and runtime behaviour over memory or another
  project's README.
- The sibling research folder
  `../Tokimeki Memorial Forever with You` is the Rev 4 evidence base. Do
  not copy its extracted files into this repository.
- Keep local dumps in `source/<disc-id>/`. Never commit anything from
  `source/` except `source/README.md`.

## Git

- Author every commit as `Matt Calvert <64328076+XanderCalvert@users.noreply.github.com>`.
- Do not add AI co-author trailers, `Co-authored-by` lines, or generated-by
  credits to git history.
- Do not change git config.
- Commit only when asked.
- Never commit dumps, extracted game files, saves, or secrets.

## Scope

- Work in this Native folder unless a task names the sibling research
  project.
- Do not start a ground-up remake.
- Keep changes small enough to verify. The first runtime proof is: open a
  Rev 4 dump, resolve one dialogue unit by ID, and fall back to Japanese.
