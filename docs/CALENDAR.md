# Calendar, stats, and hub

Index: [README.md](README.md). Runtime: `runtime/calendar.py`,
`runtime/stats.py`, `runtime/hub.py`. Host: `--hub`.

## New game

Confirmed on the local Rev 4 dump: new-game init writes 95-04-04,
weekday 1. Weekday 0 is Monday and 6 is Sunday. Start stats are
condition 100, humanities/science/arts/sports 40, trivia 32, looks 60,
guts 5, stress 0.

Day advance uses 31/30-day months, February 28, and February 29 when
the year byte is 96.

## Stats

Displayed stats are the high half of a 32-bit value. Daily commands
read 9-byte rows at `0x800B67B0`. Club rows sit at `0x800B67F8`.
Positive gains use scale 1 on weekdays and 4 on holidays, then divide
by 2 when the dump fail flag is set.

Hub prompts and stat labels come from `PSX.EXE` and use the dictionary
path.

Holiday status for weekday 5 and 6 is Highly likely from the date-plate
special case.

## Sports day

Confirmed on the local Rev 4 dump: month calendars load from
`/CDROM/FUKUTEST/CALROM.NBN` at LBA `0x9B94`. The pointer table at the
start of that file is indexed by `year * 12 + month - 0x478`. Each
month block stores the day count, the weekday of the 1st, and four
parallel day fields. Field 1 is the day type the EXE copies to
`0x800E61B4 + day`. Day type 4 writes calendar event `0x20`, and the
handler at `0x80071E98` starts scene `0x72`.

Those sports-day dates are 95-06-03, 96-06-01, and 97-06-07. Each is a
Saturday. The hub starts the sports-day menu on that date and uses the
hub sports stat, condition, and girls. After the sports-day window
closes, the hub moves to the next day. That next-day step follows the
day dispatcher, which advances the date before it reads the next queued
event. The exact return from `TAIIKU.EXN` to the hub is Highly likely.

## Girl records

Confirmed on the local Rev 4 dump: girl records are addressed from
`0x800E6150` with stride 56. New-game init writes 50 to field `0x1C2`
and 0 to field `0x1BE`. Those names are field offsets, not Confirmed
labels. Sports-day results write those fields; see
[SPORTS_DAY.md](SPORTS_DAY.md).

## Gaps

- Saturday holiday hub
- Monday date-plate glyph
- Starting club index
- Birthday biorhythm
- April 4–12 opening stretch, kept with events
- Other `CALROM.NBN` day types besides sports day
