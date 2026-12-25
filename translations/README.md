# Translation dictionaries

Each language is a folder of unit files, for example `en-GB/`.

A dictionary entry is keyed by the research catalogue unit ID. Text
segments hold the translation. Control segments stay locked, matching the
sibling project's `translations/en-GB` schema.

`python tools/lookup_unit.py` resolves a unit from the dump. If this
folder has no entry for that ID, the Japanese dump text is used.

Rules for a pack:

- Japanese from the dump is the fallback.
- A translation may be longer than the original.
- Keep name codes, speaker labels, and choice structure.
- Do not put game dumps or extracted Japanese banks in this folder.

English is first. Later languages reuse the same unit IDs.
