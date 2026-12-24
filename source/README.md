# Source dumps

Local copies of discs you own. Nothing in this folder is committed except
this README.

```
source/
  japan-rev1/
  japan-rev2/
  japan-rev4/
  japan-best/
  archives/
```

Each dump folder holds the redump-style `.cue`, Track 1 `.bin`, and Track 2
`.bin`. `archives/` holds the original zip files if you still have them.

Check every dump found here:

```powershell
python tools/check_sources.py
```
