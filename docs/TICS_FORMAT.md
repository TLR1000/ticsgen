# TICS file format

*(Nederlandstalige versie: [TICS_FORMAT.nl.md](TICS_FORMAT.nl.md))*

A TICS file is the weekly time-sheet upload file for SAP, one file per employee per week.
It is a fixed-width, single-byte text file (read and written as Latin-1) with three kinds of records.

## File

| Item | Rule |
|---|---|
| File name | `<employee id, 8 digits>.W<week, 2 digits>`, e.g. `01234567.W10` (no extension other than `.Wnn`) |
| Line ending | `CRLF` after every record, including the last one. No extra empty record at the end. |
| Order | `DK` header, then `TB` records in date order, then `EK` footer |
| Records | exactly one `DK`, zero or more `TB`, exactly one `EK` |
| Default location | On a PC the tics files are kept in `C:\tics\` (usually with one subfolder per year, e.g. `C:\tics\2026\`). `tics_gen.py` searches there for templates unless `--dir` says otherwise. |

## Reporting period and week number

A file covers a period of 7 days, **Saturday up to and including Friday**.

* The period start (Saturday) is in the header at offset 14, the end (Friday) at offset 22.
* **Week numbering:** reverse engineering shows that the ISO rule is used, with Saturday as the first day of
  the week: **week 1 is the Saturday..Friday week that contains 4 January.** The file's `<week>` counts from there,
  and the year folder is the year whose week 1 it counts from.
  It is *not* the ISO week number of the Saturday (that matches only in some years, e.g. 2025-2026).
* A year therefore has 52 or 53 weeks, and week 1 can start in the previous December
  (`W01` of 2024 starts 2023-12-30). 2024 has a `W53`; the next `W01` is then 2025-01-04.
* A booking never lies outside its file's period.
* A series of files can have gaps, but file names and periods always follow the rule above.

Examples:

| File | Period | Remark |
|---|---|---|
| 2021 `W01` | 2021-01-02 .. 2021-01-08 | Jan 4 is a Monday |
| 2022 `W01` | 2022-01-01 .. 2022-01-07 | |
| 2024 `W01` | 2023-12-30 .. 2024-01-05 | starts in the previous year, folder `2024` |
| 2024 `W53` | 2024-12-28 .. 2025-01-03 | 53-week year |
| 2025 `W01` | 2025-01-04 .. 2025-01-10 | Jan 4 is a Saturday |
| 2026 `W01` | 2026-01-03 .. 2026-01-09 | |
| 2026 `W13` | 2026-03-28 .. 2026-04-03 | the full week containing 31 March 2026 |

## Records

All offsets are **0-based, end-exclusive** (identical to Python slices). Lengths exclude the line ending. All dates are `YYYYMMDD`.

### Header `DK` and footer `EK` (135 characters)

The footer is identical to the header except for the first two characters.

| Offset | Len | Content | Example |
|---|---|---|---|
| 0:2 | 2 | record type: `DK` (header) or `EK` (footer) | `DK` |
| 2:10 | 8 | employee id, zero padded | `01234567` |
| 10:13 | 3 | constant `000` | `000` |
| 13:14 | 1 | constant `W` | `W` |
| 14:22 | 8 | period start (Saturday) | `20260307` |
| 22:30 | 8 | period end (Friday) | `20260313` |
| 30:55 | 25 | spaces | |
| 55:80 | 25 | last name, left aligned, space padded | `Doe` |
| 80:105 | 25 | first name, left aligned, space padded | `Jane` |
| 105:119 | 14 | run moment `YYYYMMDDHHMMSS`: when the file was made | `20260313160000` |
| 119:123 | 4 | format version, constant `2.55` | `2.55` |
| 123:125 | 2 | spaces | |
| 125:133 | 8 | constant `TimeCard` | `TimeCard` |
| 133:135 | 2 | spaces | |

The run moment is informational. Reverse engineering shows that it is usually later than the Friday of the
period, sometimes on that Friday and occasionally earlier. It is the same in header and footer, except that the
footer is sometimes exactly one second later.

### Time booking `TB` (361 characters)

| Offset | Len | Content | Example |
|---|---|---|---|
| 0:2 | 2 | record type `TB` | `TB` |
| 2:10 | 8 | employee id (same as header) | `01234567` |
| 10:13 | 3 | constant `000` | `000` |
| 13:21 | 8 | booking date, inside the header period | `20260310` |
| 21:40 | 19 | hours x 100, zero padded integer (`250` = 2.5 h, `800` = 8 h) | `0000000000000000800` |
| 40:64 | 24 | project / code, left aligned, space padded | `90000001` |
| 64:70 | 6 | code field. Values that occur: `0000  ` (by far the most common), `  00  `, all spaces (used by the short 4-digit codes), `000000`, `000001`, `000009`. Meaning unknown, copy verbatim | `0000  ` |
| 70:81 | 11 | spaces | |
| 81:91 | 10 | numeric code, zero padded. Mostly `0000000000`; other values (e.g. `0000000108`) occur. Meaning not documented, copy verbatim | `0000000000` |
| 91:92 | 1 | space | |
| 92:102 | 10 | `0000000000` (always zero) | `0000000000` |
| 102:141 | 39 | spaces | |
| 141:144 | 3 | constant `001` | `001` |
| 144:149 | 5 | spaces | |
| 149:361 | 212 | free-text comment, left aligned, space padded (comments of up to 66 characters occur) | `Status call` |

### Project field (40:64)

The kind of booking follows from the code:

| Code | Kind |
|---|---|
| 8 digits starting with `3` (e.g. `30000001`) | billable project |
| 7 digits starting with `9`, with or without a leading zero (`9000001` / `09000001`) | internal project |
| `9010` | annual leave |
| `9011` | special leave |
| `9015` | public holiday |
| `9020` | general sick leave |
| `9022` | doctor visit |
| `9061` | unassigned time |
| `9063` | internal meetings |
| `9002` | training |
| `9003` | training |

The 4-digit codes have an all-space code field (64:70).

**`9015` is public holiday.** Reverse engineering shows that it is only booked as exactly 8 h on Dutch public holidays
(Easter Monday, King's Day, Ascension Day, Whit Monday, Christmas Day and Boxing Day, New Year's Day, Liberation Day in some
years). Annual leave is `9010`.

The code itself sits in the first 8 positions (40:48). One oddity occurs: the field holds the same 8-digit
billable code twice, separated by a space (`30000002 30000002`).
The code follows the rules above (the first 8 characters are the project); the repetition looks like an
input artefact (cause unknown). It fits the 24 positions and is copied verbatim. Classify a record by
the first token of the field, not by the length of the whole field.

Hours: the values are whole and half hours in nearly all cases, but `0.5`, `1.5`, `6.5` and `7.5`
occur too, which is why the field is hundredths of hours.

Encoding: single-byte text. Non-ASCII characters are rare (for example `0xFC`, u-umlaut, in a
comment). The tool reads and writes the bytes unchanged (Latin-1), which is also correct for Windows-1252.

A day can have several `TB` records, also for the same project. Daily totals are not stored.

## Complete example

`examples/01234567.W10` (fictitious employee, `^M$` = CRLF):

```
DK01234567000W2026030720260313                         Doe                      Jane                     202603131600002.55  TimeCard  
TB0123456700020260309000000000000000040090000001                0000             0000000000 0000000000                                       001     Planning
TB0123456700020260309000000000000000040090000002                0000             0000000000 0000000000                                       001
...
EK01234567000W2026030720260313                         Doe                      Jane                     202603131600002.55  TimeCard  
```

## What reverse engineering shows

* Nearly every week has bookings on all five weekdays Monday..Friday (a week with four weekdays occurs).
  Weekend bookings are rare.
* Records are always in date order within a file.
* A day total is usually 8 h; other totals range from 1 to 18 h.
* A week total is at least 40 h, and usually exactly 40 h.
* Files differ from week to week. The split over projects, hours and comments is user input and cannot be
  derived from earlier files.

## Entry rules in tics

Rules for entering time in tics:

* **Kilometres** (offset 81:91) are filled on the **first entry of a day**.
* A day may have several entries with the **same code**, as long as at least one component differs:
  hours, code field, kilometres or comment. Entries that are identical in every component are not allowed.

Reverse engineering shows that both rules hold in the recent files (from 2025 `W50` on). Older files break them
regularly: kilometres on a later entry and identical entries occur.

Two other things are visible in the recent files (from 2025 `W42` on), but they are observations and not known tics
rules: only whole hours occur, and only one entry per day has kilometres. Older files have days with
fractional hours and days with kilometres on several entries.

## Generated weeks: rules

`tics_gen.py` builds each missing week from the newest known file (the template), under these rules.
**The generation rules are practical choices. They are not necessarily the rules of entering time in tics**
(previous section); a generated file satisfies both. The details under "How a day is built" are choices made by the tool.

1. **8 hours per working day, 40 per week.** Monday to Friday get exactly 8 hours each.
2. **Nothing on Saturday or Sunday.** Weekend entries in the template are not copied.
3. **Always whole hours.** No entry has half hours or other fractions.
4. **Public holidays** are booked correctly: one single entry of 8 hours on code `9015`, with no
   kilometres and no comment, and no other entry on that day. The calendar is the Dutch one
   (`nl_holidays` in the script, see "Public holidays 2026 and 2027" below): New Year's Day, Easter Monday,
   King's Day (26 April if 27 April is a Sunday), Ascension Day, Whit Monday, Christmas Day, Boxing Day, and
   Liberation Day only in years divisible by 5. Good Friday is on the official list but is not booked as a holiday.
   Reverse engineering shows that `9015` is only booked on these days, and that these days are booked on `9015`,
   with an occasional exception for a holiday that was worked.
5. **Codes that are never generated:** all absence (`9010`, `9011`, `9020`, `9022`), `9061` (unassigned time) and
   training (`9002`, `9003`). `9015` appears only on public holidays. A template day that contains any of these
   is not copied; an ordinary day of the template is used instead.
6. **Kilometres on one entry per day**, the first one (practical: tics itself only requires that kilometres are on
   the first entry), and **no identical entries** on a day (a tics rule).

### Public holidays 2026 and 2027

Official holidays as published by the Rijksoverheid
([Wanneer zijn de officiële feestdagen in Nederland?](https://www.rijksoverheid.nl/documenten/vraag-en-antwoord/arbeidsovereenkomst-en-cao/officiele-feestdagen),
read on 2026-11-30). The tool uses these dates for 2026 and 2027 (`OFFICIAL_HOLIDAYS` in `tics_gen.py`) and a calculation for other years.

| Holiday | 2026 | 2027 | Booked on `9015` |
|---|---|---|---|
| New Year's Day | Thu 1 Jan | Fri 1 Jan | yes |
| Good Friday | Fri 3 Apr | Fri 26 Mar | **no**, see below |
| Easter Sunday / Easter Monday | 5 / 6 Apr | 28 / 29 Mar | Monday yes (Sunday is a weekend day) |
| King's Day | Mon 27 Apr | Tue 27 Apr | yes |
| Liberation Day | Tue 5 May | Wed 5 May | **no**, see below |
| Ascension Day | Thu 14 May | Thu 6 May | yes |
| Whit Sunday / Whit Monday | 24 / 25 May | 16 / 17 May | Monday yes (Sunday is a weekend day) |
| Christmas Day | Fri 25 Dec | Sat 25 Dec | 2026 yes, 2027 falls on a weekend |
| Boxing Day | Sat 26 Dec | Sun 26 Dec | falls on a weekend |

Good Friday and Liberation Day are on the official list, but the same page says there is no legal right to a day off on an
official holiday: the collective agreement or employment contract decides. In practice (as reverse engineering shows) Good Friday is booked as an
ordinary working day and Liberation Day only in years divisible by 5 (2020, 2025), and the tool follows that practice.
To book Good Friday as a holiday, remove `"Good Friday"` from `NOT_BOOKED_HOLIDAYS` in `tics_gen.py`.

How a day is built:

* The day is taken from the template day with the **same weekday**. If the template has no ordinary day for that weekday
  (missing, weekend, or containing a code from rule 5), the **first ordinary day of the template** is used.
  If the template has no ordinary day at all, the tool stops with an error.
* The **8 hours are spread in proportion** over the entries of that day, in whole hours: every entry gets its share of the 8 hours
  according to its hours in the template, rounded down; the hours that are left go to the entries with the largest remainder
  (on a tie the earlier entry). Entries that end up with 0 hours are dropped.
  Examples: 6 + 3 + 2 hours (11 h) becomes 4 + 2 + 2; 2.5 + 5.5 hours becomes 3 + 5; a day of 10 hours on one code becomes 8.
  A template day that already consists of whole hours and adds up to 8 stays as it is.
* **Kilometres:** the first kilometre value found on the day is put on the first entry, and cleared on the other entries
  (values are not added up).
* Entries that become **identical** are merged into one entry (hours added up).
* Everything else (project, code field, comment) is copied unchanged.

A template that already follows the rules (such as a recent file) therefore gives weeks that differ from it
only in the dates. The header and footer change in the period and the run moment only (the run date is the Friday of the week).
The file name and folder follow the week numbering above. Because every week comes from the same template,
generated weeks look alike (except where a holiday falls).

Tested by generating weeks from many different templates: every generated week satisfies rules 1 to 6. A template that
consists only of excluded codes gives an error.

The split of hours over projects is still an assumption (a copy of the template); it is not what the user
would have entered.
