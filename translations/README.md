# Translation dictionaries

Each language is a folder of unit files, for example `en-GB/`.

A dictionary entry is keyed by the research catalogue unit ID. Text
segments hold the translation. Control segments stay locked, matching the
sibling project's `translations/en-GB` schema.

Example shape:

```json
{
  "f15b7969b38797d9": {
    "id": "f15b7969b38797d9",
    "source_unit_sha256": "...",
    "status": "translated",
    "segments": [
      { "type": "text", "source_segment": 0, "english": "..." },
      { "type": "control_ref", "source_segment": 1 },
      { "type": "text", "source_segment": 2, "english": "..." }
    ]
  }
}
```

Only `english` in `text` segments is editable. `control_ref` and
`suspect_ref` stay locked.

`python tools/lookup_unit.py` resolves a unit from the dump. If this
folder has no entry for that ID, the Japanese dump text is used.
`runtime/host.py` loads `en-GB/` by default. Pass `--dict` to point the
host at another language pack folder.

Boot and name-entry strings use a shorter entry in `BOOT.json`. The ID
is still the first 16 hex digits of SHA-256, over dump path, offset, and
raw bytes. `english` is the player-facing line. `{name}` is replaced
with the full name on the opening narration.

Rules for a pack:

- Japanese from the dump is the fallback.
- A translation may be longer than the original.
- Keep name codes, speaker labels, and choice structure.
- Leave pointer-prefix text segments empty. The renderer skips those
  bytes and draws the spoken line.
- Keep `{name}` in an opening line that inserts the player name.
- Do not put game dumps or extracted Japanese banks in this folder.

English is first. Later languages reuse the same unit IDs.
