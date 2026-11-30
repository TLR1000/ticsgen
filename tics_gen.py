#!/usr/bin/env python3
"""Generate weekly TICS time-sheet upload files.

A TICS file is a fixed-width text file with one header record (DK), one record
per booked activity (TB) and a footer record (EK). See docs/TICS_FORMAT.md.

Generation rules: the TB records of the newest known file are the template.
These are practical choices for generating, not necessarily the rules of entering
time in tics. Every generated week follows them:
  * Monday..Friday get exactly 8 hours each (40 per week), nothing on Saturday/Sunday.
  * Only whole hours are booked.
  * A Dutch public holiday is one booking of 8 hours on code 9015.
  * Other days copy the template day with the same weekday, with the hours spread
    in proportion over its entries to make 8 whole hours. Template days with
    absence, unassigned time (9061) or training (9002, 9003) are not copied; those
    codes are never written (except 9015 on holidays).
  * Kilometres on one entry per day, the first; no identical entries on a day
    (the first part is stricter than tics requires).
Header and footer change only in the period and the run moment.

Usage:
  python tics_gen.py --template 01234567.W10 --end 2026-03-31
  python tics_gen.py --employee-id 1234567 --dir ./my_tics_files --end 2026-03-31

Standard library only, Python 3.8+.
"""
import argparse
import datetime as dt
import re
import sys
from pathlib import Path
from typing import NamedTuple

ENCODING = "latin-1"      # byte-transparent; single-byte text (only 0xFC, u-umlaut, occurs)
EOL = "\r\n"
HEADER_LEN = 135          # DK / EK records, without line ending
TB_LEN = 361              # TB records, without line ending
FILE_RE = re.compile(r"^(\d{8})\.W(\d{2})$")
DEFAULT_TICS_DIR = Path("C:\\tics")   # default location of tics files on a PC


# Short 4-digit codes (non-project time).
SHORT_CODES = {
    "9002": "training",
    "9003": "training",
    "9010": "annual leave",
    "9011": "special leave",
    "9015": "public holiday",
    "9020": "general sick leave",
    "9022": "doctor visit",
    "9061": "unassigned time",
    "9063": "internal meetings",
}
ABSENCE_CODES = ("9010", "9011", "9015", "9020", "9022")
# Codes that are never copied into generated weeks: absence is handled by the
# generator itself (only public holidays, on 9015); unassigned time (9061) and
# training (9002, 9003) are not booked in generated files.
NOT_GENERATED = ABSENCE_CODES + ("9061", "9002", "9003")


class TicsError(Exception):
    pass


def rule_violations(template):
    """Check the tics entry rules on a template; return a list of readable problems.

    These are the rules of entering time in tics (not the practical rules used
    for generating, see build_week_records):
    1. Kilometres (offset 81:91) may only be filled on the first entry of a day.
    2. Entries on one day may not be identical: with the same code, at least one
       other component (hours, code field, kilometres, comment) must differ.
    Reverse engineering shows that both hold in recent files (from 2025 W50), but not in older ones.
    """
    days = {}
    for rec in template.tb_records:
        days.setdefault(rec[13:21], []).append(rec)
    problems = []
    for date, recs in days.items():
        for i, rec in enumerate(recs[1:], start=2):
            if _km(rec):
                problems.append("%s: kilometres on entry %d of the day (only entry 1 may have them)"
                                % (date, i))
        seen = set()
        for rec in recs:
            if rec[21:] in seen:
                problems.append("%s: identical entries for code %s" % (date, rec[40:64].strip()))
            seen.add(rec[21:])
    return problems


def excluded_in(template):
    """Codes in the template that are not copied (absence, unassigned time), as {code: meaning}."""
    found = {r[40:64].strip() for r in template.tb_records}
    return {c: SHORT_CODES[c] for c in NOT_GENERATED if c in found}


# --------------------------------------------------------------------------
# public holidays and day building
# --------------------------------------------------------------------------

HOLIDAY_CODE = "9015"
DAY_HUNDREDTHS = 800      # 8 hours per working day, 40 per week


def easter_sunday(year):
    """Gregorian Easter (anonymous algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


# Official Dutch holidays as published by the Rijksoverheid ("Wanneer zijn de officiële
# feestdagen in Nederland?", https://www.rijksoverheid.nl/documenten/vraag-en-antwoord/
# arbeidsovereenkomst-en-cao/officiele-feestdagen, read 2026-11-30).
OFFICIAL_HOLIDAYS = {
    2026: [("New Year's Day", "2026-01-01"), ("Good Friday", "2026-04-03"),
           ("Easter Sunday", "2026-04-05"), ("Easter Monday", "2026-04-06"),
           ("King's Day", "2026-04-27"), ("Liberation Day", "2026-05-05"),
           ("Ascension Day", "2026-05-14"), ("Whit Sunday", "2026-05-24"),
           ("Whit Monday", "2026-05-25"), ("Christmas Day", "2026-12-25"),
           ("Boxing Day", "2026-12-26")],
    2027: [("New Year's Day", "2027-01-01"), ("Good Friday", "2027-03-26"),
           ("Easter Sunday", "2027-03-28"), ("Easter Monday", "2027-03-29"),
           ("King's Day", "2027-04-27"), ("Liberation Day", "2027-05-05"),
           ("Ascension Day", "2027-05-06"), ("Whit Sunday", "2027-05-16"),
           ("Whit Monday", "2027-05-17"), ("Christmas Day", "2027-12-25"),
           ("Boxing Day", "2027-12-26")],
}
# Official holidays that are NOT booked on 9015. There is no legal right to a day off on a
# holiday; in practice Good Friday is booked as a working day and Liberation Day only in
# years divisible by 5 (2020, 2025), neither of which is in the table years. The two
# Sundays are on a weekend anyway.
NOT_BOOKED_HOLIDAYS = {"Good Friday", "Liberation Day", "Easter Sunday", "Whit Sunday"}


def nl_holidays(year):
    """Dutch public holidays {date: name} that are booked on code 9015.

    For the years in OFFICIAL_HOLIDAYS the official dates are used (minus
    NOT_BOOKED_HOLIDAYS). For other years the dates are calculated (this matches how
    holidays are booked in practice): New Year, Easter Monday, King's Day (26 April when 27 April
    is a Sunday), Ascension Day, Whit Monday, Christmas Day and Boxing Day, plus
    Liberation Day in years divisible by 5 only. Good Friday is never booked as holiday.
    """
    if year in OFFICIAL_HOLIDAYS:
        return {dt.date.fromisoformat(day): name for name, day in OFFICIAL_HOLIDAYS[year]
                if name not in NOT_BOOKED_HOLIDAYS}
    return calculated_holidays(year)


def calculated_holidays(year):
    """The holiday calendar by calculation (see nl_holidays)."""
    easter = easter_sunday(year)
    kings_day = dt.date(year, 4, 27)
    if kings_day.weekday() == 6:
        kings_day -= dt.timedelta(days=1)
    days = {
        dt.date(year, 1, 1): "New Year's Day",
        easter + dt.timedelta(days=1): "Easter Monday",
        kings_day: "King's Day",
        easter + dt.timedelta(days=39): "Ascension Day",
        easter + dt.timedelta(days=50): "Whit Monday",
        dt.date(year, 12, 25): "Christmas Day",
        dt.date(year, 12, 26): "Boxing Day",
    }
    if year % 5 == 0:
        days[dt.date(year, 5, 5)] = "Liberation Day"
    return days


def format_tb(employee_id, date, hundredths, code, code_field="", km=0, comment=""):
    """Build one TB record (layout: docs/TICS_FORMAT.md)."""
    return ("TB" + employee_id + "000" + date.strftime("%Y%m%d") + "%019d" % hundredths
            + code.ljust(24) + code_field.ljust(6) + " " * 11 + "%010d" % km + " " + "0" * 10
            + " " * 39 + "001" + " " * 5 + comment).ljust(TB_LEN)


def _hours(rec):
    return int(rec[21:40])


def _with_hours(rec, hundredths):
    return rec[:21] + "%019d" % hundredths + rec[40:]


def _km(rec):
    return int(rec[81:91]) if rec[81:91].strip() else 0


def _with_km(rec, km):
    return rec[:81] + "%010d" % km + rec[91:]


def _is_excluded(rec):
    return rec[40:64].strip() in NOT_GENERATED


def scale_day(recs, target=DAY_HUNDREDTHS):
    """Spread the target hours over the entries of a day in proportion to their hours,
    in whole hours (largest remainder, ties to the earlier entry). Entries that
    end up with 0 hours are dropped."""
    recs = list(recs)
    total = sum(_hours(r) for r in recs)
    if total == 0:
        return []
    whole = target // 100
    floors, remainders = [], []
    for rec in recs:
        q, rem = divmod(_hours(rec) * whole, total)
        floors.append(q)
        remainders.append(rem)
    order = sorted(range(len(recs)), key=lambda i: (-remainders[i], i))
    for i in order[:whole - sum(floors)]:
        floors[i] += 1
    return [_with_hours(rec, q * 100) for rec, q in zip(recs, floors) if q]


def merge_identical(recs):
    """Merge entries that are identical in every component (hours add up).

    Entries of one day may share a code, but at least one component (hours,
    code field, kilometres, comment) must differ. Repeats until nothing is identical.
    """
    recs = list(recs)
    while len({r[21:] for r in recs}) < len(recs):
        merged = {}
        for rec in recs:
            key = rec[21:]
            if key in merged:
                merged[key] = _with_hours(merged[key], _hours(merged[key]) + _hours(rec))
            else:
                merged[key] = rec
        recs = list(merged.values())
    return recs


def normalise_day(recs):
    """Apply the day rules: 8 whole hours spread in proportion, one kilometre
    entry (the first entry, with the first kilometre value found), no identical entries."""
    km = next((k for k in map(_km, recs) if k), 0)
    scaled = [_with_km(r, 0) for r in scale_day(recs)]
    scaled[0] = _with_km(scaled[0], km)
    # kilometres first: moving them can make two entries identical
    return merge_identical(scaled)


def build_week_records(template, saturday, friday):
    """TB records for one generated week (Saturday..Friday).

    Monday..Friday get 8 hours each (40 per week); Saturday and Sunday stay empty.
    A public holiday is a single 8 hour booking on code 9015. Every other day is
    taken from the template day with the same weekday; if that day is missing or
    contains absence (leave, sick, holiday), unassigned time (9061) or training
    (9002, 9003), the first ordinary template day is used. Those codes are never
    written, except 9015 on public holidays.
    """
    by_date = {}
    for rec in template.tb_records:
        by_date.setdefault(rec[13:21], []).append(rec)
    ordinary = {}                                  # weekday -> records of an ordinary day
    first_ordinary = None
    for date_str in sorted(by_date):
        day = by_date[date_str]
        weekday = dt.datetime.strptime(date_str, "%Y%m%d").date().weekday()
        if weekday < 5 and not any(_is_excluded(r) for r in day):
            ordinary.setdefault(weekday, day)
            first_ordinary = first_ordinary or day
    if first_ordinary is None:
        raise TicsError("%s has no ordinary working day to copy (only absence, 9061, "
                        "training or weekend)" % template.path)
    holidays = nl_holidays(friday.year)
    holidays.update(nl_holidays(saturday.year))
    out = []
    for offset in range(2, 7):                     # Monday..Friday
        day = saturday + dt.timedelta(days=offset)
        if day in holidays:
            out.append(format_tb(template.employee_id, day, DAY_HUNDREDTHS, HOLIDAY_CODE))
            continue
        source = ordinary.get(day.weekday(), first_ordinary)
        for rec in normalise_day(source):
            out.append(rec[:13] + day.strftime("%Y%m%d") + rec[21:])
    return out


# --------------------------------------------------------------------------
# dates and weeks
# --------------------------------------------------------------------------

def parse_date(text):
    """Accept YYYY-MM-DD, YYYYMMDD or DD-MM-YYYY."""
    for fmt in ("%Y-%m-%d", "%Y%m%d", "%d-%m-%Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise argparse.ArgumentTypeError("invalid date %r (use YYYY-MM-DD)" % text)


def week_window(day):
    """Return (saturday, friday) of the Saturday..Friday period containing day."""
    friday = day + dt.timedelta(days=(4 - day.weekday()) % 7)
    return friday - dt.timedelta(days=6), friday


def _week1_saturday(year):
    """Saturday that starts week 1 of `year`: the Saturday-first week containing 4 January."""
    jan4 = dt.date(year, 1, 4)
    return jan4 - dt.timedelta(days=(jan4.weekday() - 5) % 7)


def tics_week(saturday):
    """(year, week) used in folder and file name.

    Weeks run Saturday..Friday. Week 1 is the week containing 4 January (the
    ISO rule, but with Saturday as first day of the week). A year has 52 or 53
    weeks; 2024 is a year with 53 weeks.
    """
    year = saturday.year + 1
    while _week1_saturday(year) > saturday:
        year -= 1
    return year, (saturday - _week1_saturday(year)).days // 7 + 1


def shift_to_week(old_date, friday):
    """Same weekday as old_date, inside the period that ends on friday."""
    return friday - dt.timedelta(days=(friday.weekday() - old_date.weekday()) % 7)


# --------------------------------------------------------------------------
# reading
# --------------------------------------------------------------------------

class TicsFile:
    def __init__(self, path, header, tb_records, footer):
        self.path = path
        self.header = header
        self.tb_records = tb_records
        self.footer = footer

    @property
    def employee_id(self):
        return self.header[2:10]

    @property
    def start(self):
        return dt.datetime.strptime(self.header[14:22], "%Y%m%d").date()

    @property
    def end(self):
        return dt.datetime.strptime(self.header[22:30], "%Y%m%d").date()

    @property
    def run_time(self):
        return self.header[113:119]   # HHMMSS part of the run moment


def parse_ticsfile(data, name):
    """Parse the bytes of a tics file; `name` is only used in error messages."""
    text = data.decode(ENCODING)
    lines = text.replace("\r\n", "\n").split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    problems = []
    if len(lines) < 2:
        raise TicsError("%s: too short to be a tics file" % name)
    if not lines[0].startswith("DK") or len(lines[0]) != HEADER_LEN:
        problems.append("line 1 is not a %d-char DK header" % HEADER_LEN)
    if not lines[-1].startswith("EK") or len(lines[-1]) != HEADER_LEN:
        problems.append("last line is not a %d-char EK footer" % HEADER_LEN)
    tb = []
    for n, line in enumerate(lines[1:-1], start=2):
        if not line.startswith("TB") or len(line) != TB_LEN:
            problems.append("line %d is not a %d-char TB record" % (n, TB_LEN))
        else:
            tb.append(line)
    if problems:
        raise TicsError("%s: %s" % (name, "; ".join(problems[:5])))
    try:
        f = TicsFile(name, lines[0], tb, lines[-1])
        f.start, f.end
    except ValueError as exc:
        raise TicsError("%s: bad dates in header (%s)" % (name, exc))
    return f


def read_ticsfile(path):
    path = Path(path)
    f = parse_ticsfile(path.read_bytes(), str(path))
    f.path = path
    return f


def find_latest(employee_id, search_dir):
    """Newest file (by period start date) for this employee below search_dir."""
    prefix = "%08d" % int(employee_id)
    base = Path(search_dir)
    found = []
    for p in sorted(base.rglob("*")):
        m = FILE_RE.match(p.name)
        if not (m and m.group(1) == prefix and p.is_file()):
            continue
        try:
            f = read_ticsfile(p)
        except TicsError as exc:
            print("warning: skipped %s" % exc, file=sys.stderr)
            continue
        found.append(f)
    if not found:
        raise TicsError("no tics file for employee %s found below %s"
                        % (prefix, search_dir))
    # newest period wins; for copies of the same week (e.g. an old/ folder)
    # the one closest to the search folder wins
    best = max(found, key=lambda f: (f.start, -len(f.path.relative_to(base).parts)))
    duplicates = sum(1 for f in found if f.start == best.start) - 1
    if duplicates:
        print("note: %d other copy/copies of the same week found, using %s"
              % (duplicates, best.path), file=sys.stderr)
    return best


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------

def render(template, saturday, friday, run_time, apply_rules=True):
    """Build the file content (str) for the period saturday..friday.

    apply_rules=False only moves the template's records to the same weekdays
    (a verbatim copy, used to test the file format); the default builds a week
    that follows the generation rules.
    """
    run_moment = friday.strftime("%Y%m%d") + run_time

    def fix_header(rec):
        rec = rec[:14] + saturday.strftime("%Y%m%d") + friday.strftime("%Y%m%d") + rec[30:]
        return rec[:105] + run_moment + rec[119:]

    if apply_rules:
        records = build_week_records(template, saturday, friday)
    else:
        records = []
        for rec in template.tb_records:
            old = dt.datetime.strptime(rec[13:21], "%Y%m%d").date()
            records.append(rec[:13] + shift_to_week(old, friday).strftime("%Y%m%d") + rec[21:])
    out = [fix_header(template.header)] + records + [fix_header(template.footer)]
    return EOL.join(out) + EOL


class GeneratedFile(NamedTuple):
    year: int          # year folder
    week: int
    name: str          # <employee id>.Wnn
    start: dt.date     # Saturday
    end: dt.date       # Friday
    content: str       # file content, one character per byte (ENCODING)


def generate_files(template, end, start=None, run_time=None):
    """Build, in memory, one file per week from `start` (default: week after the
    template) up to and including the full week that contains `end`."""
    first_sat, _ = week_window(start or template.end + dt.timedelta(days=1))
    _, last_fri = week_window(end)
    if first_sat > last_fri:
        raise TicsError("nothing to generate: the template (%s..%s) already covers %s"
                        % (template.start, template.end, end))
    files = []
    sat = first_sat
    while sat < last_fri:
        fri = sat + dt.timedelta(days=6)
        year, week = tics_week(sat)
        files.append(GeneratedFile(year, week, "%s.W%02d" % (template.employee_id, week), sat, fri,
                                   render(template, sat, fri, run_time or template.run_time)))
        sat += dt.timedelta(days=7)
    return files


def generate(template, end, start=None, out_dir=Path("out"), flat=False,
             force=False, run_time=None, dry_run=False):
    """Write the files from generate_files to disk (a `<year>/` folder each unless
    `flat`). Existing files are kept unless `force`. Returns the paths."""
    written = []
    for gf in generate_files(template, end, start, run_time):
        target_dir = Path(out_dir) if flat else Path(out_dir) / str(gf.year)
        target = target_dir / gf.name
        if target.exists() and not force:
            print("exists, skipped: %s (use --force)" % target)
            continue
        print("%s %s  %s .. %s" % ("would write" if dry_run else "writing", target, gf.start, gf.end))
        if not dry_run:
            target_dir.mkdir(parents=True, exist_ok=True)
            target.write_bytes(gf.content.encode(ENCODING))
        written.append(target)
    return written


def template_notes(template):
    """Remarks about the template that the user should see, as a list of texts."""
    notes = []
    problems = rule_violations(template)
    if problems:
        notes.append("the template breaks the tics entry rules (%d); the generated weeks are corrected:\n  %s"
                     % (len(problems), "\n  ".join(problems[:5] + (["..."] if len(problems) > 5 else []))))
    skipped = excluded_in(template)
    if skipped:
        notes.append("the template contains bookings that are never generated (%s); those days "
                     "are not copied, an ordinary template day is used instead."
                     % ", ".join("%s %s" % kv for kv in skipped.items()))
    return notes


# --------------------------------------------------------------------------
# command line
# --------------------------------------------------------------------------

def run_time_arg(text):
    if text == "now":
        return dt.datetime.now().strftime("%H%M%S")
    if re.fullmatch(r"\d{2}:\d{2}:\d{2}|\d{6}", text):
        return text.replace(":", "")
    raise argparse.ArgumentTypeError("use HH:MM:SS or 'now'")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate weekly TICS upload files.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--employee-id", help="employee id; newest file for this id is the template")
    src.add_argument("--template", type=Path, help="tics file to use as template")
    ap.add_argument("--end", type=parse_date, required=True,
                    help="generate up to and including the full week containing this date")
    ap.add_argument("--start", type=parse_date,
                    help="first date to cover (default: week after the template)")
    ap.add_argument("--dir", type=Path, default=DEFAULT_TICS_DIR,
                    help="with --employee-id: folder searched recursively for template files "
                         "(default: C:\\tics)")
    ap.add_argument("--out", type=Path, default=Path("out"),
                    help="output folder (default: ./out)")
    ap.add_argument("--flat", action="store_true", help="no <year>/ subfolders in the output")
    ap.add_argument("--force", action="store_true", help="overwrite existing output files")
    ap.add_argument("--dry-run", action="store_true", help="show what would be written")
    ap.add_argument("--run-time", type=run_time_arg,
                    help="HH:MM:SS written in header/footer (default: the template's time; 'now' = clock)")
    args = ap.parse_args(argv)
    try:
        template = (read_ticsfile(args.template) if args.template
                    else find_latest(args.employee_id, args.dir))
        print("template: %s (%s .. %s)" % (template.path, template.start, template.end))
        for note in template_notes(template):
            print("note: " + note, file=sys.stderr)
        generate(template, args.end, args.start, args.out, args.flat,
                 args.force, args.run_time, args.dry_run)
    except (TicsError, ValueError, OSError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
