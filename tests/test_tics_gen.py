import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))
import tics_gen as tg  # noqa: E402
import web_api  # noqa: E402

EXAMPLE = ROOT / "examples" / "01234567.W10"
D = dt.date


class WeekRules(unittest.TestCase):
    def test_window_from_any_weekday(self):
        want = (D(2026, 3, 28), D(2026, 4, 3))
        for day in (D(2026, 3, 28), D(2026, 3, 29), D(2026, 3, 30),    # Sat, Sun, Mon
                    D(2026, 3, 31), D(2026, 4, 3)):                    # Tue, Fri
            self.assertEqual(tg.week_window(day), want)
        self.assertEqual(tg.week_window(D(2026, 4, 4))[0], D(2026, 4, 4))  # next Saturday

    def test_week_numbers(self):
        # (Saturday that starts the period, expected (year, week))
        real = [
            (D(2020, 1, 4), (2020, 1)), (D(2020, 12, 26), (2020, 52)),
            (D(2021, 1, 2), (2021, 1)), (D(2022, 1, 1), (2022, 1)),      # not ISO of the Saturday
            (D(2022, 12, 24), (2022, 52)), (D(2022, 12, 31), (2023, 1)),
            (D(2023, 2, 25), (2023, 9)), (D(2023, 12, 30), (2024, 1)),   # W01 starts in December
            (D(2024, 12, 28), (2024, 53)),                               # 53-week year
            (D(2025, 1, 4), (2025, 1)), (D(2025, 12, 27), (2025, 52)),
            (D(2026, 1, 3), (2026, 1)), (D(2026, 3, 14), (2026, 11)),
            (D(2026, 3, 28), (2026, 13)),
        ]
        for sat, expected in real:
            with self.subTest(sat=sat):
                self.assertEqual(tg.tics_week(sat), expected)

    def test_shift_keeps_weekday(self):
        fri = D(2026, 4, 3)
        self.assertEqual(tg.shift_to_week(D(2026, 3, 9), fri), D(2026, 3, 30))   # Mon
        self.assertEqual(tg.shift_to_week(D(2026, 3, 13), fri), D(2026, 4, 3))   # Fri
        self.assertEqual(tg.shift_to_week(D(2026, 3, 7), fri), D(2026, 3, 28))   # Sat
        self.assertEqual(tg.shift_to_week(D(2026, 3, 8), fri), D(2026, 3, 29))   # Sun


class Holidays(unittest.TestCase):
    def test_official_table_2026_and_2027(self):
        # dates as published by the Rijksoverheid
        official = {y: {n: d for n, d in tg.OFFICIAL_HOLIDAYS[y]} for y in (2026, 2027)}
        self.assertEqual(official[2026]["Good Friday"], "2026-04-03")
        self.assertEqual(official[2026]["Easter Monday"], "2026-04-06")
        self.assertEqual(official[2026]["Ascension Day"], "2026-05-14")
        self.assertEqual(official[2026]["Whit Monday"], "2026-05-25")
        self.assertEqual(official[2027]["Good Friday"], "2027-03-26")
        self.assertEqual(official[2027]["Easter Monday"], "2027-03-29")
        self.assertEqual(official[2027]["King's Day"], "2027-04-27")
        self.assertEqual(official[2027]["Ascension Day"], "2027-05-06")
        self.assertEqual(official[2027]["Whit Monday"], "2027-05-17")
        self.assertEqual(official[2027]["Christmas Day"], "2027-12-25")

    def test_booked_holidays_2026(self):
        h = tg.nl_holidays(2026)
        self.assertEqual(sorted(h), [D(2026, 1, 1), D(2026, 4, 6), D(2026, 4, 27), D(2026, 5, 14),
                                     D(2026, 5, 25), D(2026, 12, 25), D(2026, 12, 26)])
        self.assertNotIn(D(2026, 4, 3), h)              # Good Friday: official, but booked as a working day
        self.assertNotIn(D(2026, 5, 5), h)              # Liberation Day: only every 5th year

    def test_booked_holidays_2027(self):
        h = tg.nl_holidays(2027)
        self.assertEqual(sorted(h), [D(2027, 1, 1), D(2027, 3, 29), D(2027, 4, 27), D(2027, 5, 6),
                                     D(2027, 5, 17), D(2027, 12, 25), D(2027, 12, 26)])
        self.assertNotIn(D(2027, 3, 26), h)

    def test_calculation_agrees_with_the_official_table(self):
        for year in (2026, 2027):
            self.assertEqual(tg.calculated_holidays(year), tg.nl_holidays(year))

    def test_calculated_years(self):
        self.assertIn(D(2025, 5, 5), tg.nl_holidays(2025))           # lustrum
        self.assertIn(D(2025, 4, 26), tg.nl_holidays(2025))          # 27 April is a Sunday
        self.assertIn(D(2020, 5, 5), tg.nl_holidays(2020))
        self.assertEqual(tg.easter_sunday(2024), D(2024, 3, 31))


def make_template(day_specs, tmp):
    """Template file with one week (Sat 2026-03-07..Fri 2026-03-13) built from
    {day_of_march: [(code, hours, km, comment), ...]}."""
    example = tg.read_ticsfile(EXAMPLE)
    recs = [tg.format_tb("01234567", D(2026, 3, d), int(h * 100), code, "0000", km, c)
            for d, entries in sorted(day_specs.items()) for code, h, km, c in entries]
    path = Path(tmp) / "t.W10"
    content = tg.EOL.join([example.header] + recs + [example.footer]) + tg.EOL
    path.write_bytes(content.encode(tg.ENCODING))
    return tg.read_ticsfile(path)


class WeekRules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def week(self, template, sat):
        recs = tg.build_week_records(template, sat, sat + dt.timedelta(days=6))
        days = {}
        for r in recs:
            days.setdefault(r[13:21], []).append(r)
        return recs, days

    def test_eight_hours_per_day_forty_per_week_no_weekend(self):
        # template with odd days: 10 h, 6 h, weekend work, and a missing Friday
        t = make_template({9: [("90000001", 10, 0, "")], 10: [("90000001", 6, 0, "")],
                           11: [("90000001", 8, 0, "")], 12: [("90000001", 8, 0, "")],
                           7: [("90000001", 4, 0, "Sat")], 8: [("90000001", 2, 0, "Sun")]}, self.tmp.name)
        recs, days = self.week(t, D(2026, 3, 21))
        self.assertEqual(sorted(days), ["20260323", "20260324", "20260325", "20260326", "20260327"])
        for day in days.values():
            self.assertEqual(sum(int(r[21:40]) for r in day), 800)
        self.assertEqual(sum(int(r[21:40]) for r in recs), 4000)

    def test_public_holiday_is_one_9015_booking(self):
        t = tg.read_ticsfile(EXAMPLE)
        # week 2026-04-04..04-10 contains Easter Monday (6 April)
        recs, days = self.week(t, D(2026, 4, 4))
        monday = days["20260406"]
        self.assertEqual(len(monday), 1)
        self.assertEqual(monday[0][40:64].strip(), "9015")
        self.assertEqual(int(monday[0][21:40]), 800)
        self.assertEqual(monday[0][81:91], "0" * 10)
        self.assertEqual(monday[0][149:].strip(), "")
        self.assertEqual(sum(int(r[21:40]) for r in recs), 4000)
        # Good Friday (3 April) is an ordinary day
        _, days = self.week(t, D(2026, 3, 28))
        self.assertNotIn("9015", [r[40:64].strip() for r in days["20260403"]])

    def test_excluded_codes_are_never_written(self):
        t = make_template({9: [("9010", 8, 0, "")], 10: [("90000001", 8, 0, "")],
                           11: [("9061", 8, 0, "")], 12: [("9002", 4, 0, ""), ("90000002", 4, 0, "")],
                           13: [("9003", 8, 0, "")]}, self.tmp.name)
        for sat in (D(2026, 3, 21), D(2026, 7, 4)):
            recs, days = self.week(t, sat)
            self.assertEqual(len(days), 5)
            codes = {r[40:64].strip() for r in recs}
            self.assertEqual(codes, {"90000001"})        # every day copies the one ordinary day

    def test_no_ordinary_day_is_an_error(self):
        t = make_template({9: [("9010", 8, 0, "")], 10: [("9061", 8, 0, "")]}, self.tmp.name)
        with self.assertRaises(tg.TicsError):
            self.week(t, D(2026, 3, 21))

    def test_rule_violations_reports_tics_entry_rules_only(self):
        # km on entry 2 and identical entries are tics rule violations; fractional hours are not
        t = make_template({9: [("90000001", 2.5, 0, "a"), ("90000002", 5.5, 107, "b"),
                               ("90000002", 5.5, 107, "b")]}, self.tmp.name)
        text = " ".join(tg.rule_violations(t))
        self.assertIn("kilometres on entry 2", text)
        self.assertIn("identical entries", text)
        fractional = make_template({9: [("90000001", 2.5, 0, "a"), ("90000002", 5.5, 0, "b")]}, self.tmp.name)
        self.assertEqual(tg.rule_violations(fractional), [])

    def test_kilometres_only_on_first_entry(self):
        t = make_template({9: [("90000001", 2, 0, "a"), ("90000001", 2, 110, "b"), ("90000002", 4, 110, "")],
                           10: [("90000001", 8, 0, "")], 11: [("90000001", 8, 0, "")],
                           12: [("90000001", 8, 0, "")], 13: [("90000001", 8, 0, "")]}, self.tmp.name)
        _, days = self.week(t, D(2026, 3, 21))
        monday = days["20260323"]
        self.assertEqual([int(r[81:91]) for r in monday], [110, 0, 0])
        self.assertEqual(tg.rule_violations(tg.TicsFile(None, "", [r for d in days.values() for r in d], "")), [])

    def test_kilometres_stay_when_already_on_first_entry(self):
        t = tg.read_ticsfile(EXAMPLE)
        _, days = self.week(t, D(2026, 3, 21))
        self.assertEqual([int(r[81:91]) for r in days["20260325"]], [108, 0])

    def test_identical_entries_are_merged(self):
        t = make_template({9: [("90000001", 4, 0, "x"), ("90000001", 4, 0, "x")],
                           10: [("90000001", 8, 0, "")], 11: [("90000001", 8, 0, "")],
                           12: [("90000001", 8, 0, "")], 13: [("90000001", 8, 0, "")]}, self.tmp.name)
        _, days = self.week(t, D(2026, 3, 21))
        monday = days["20260323"]
        self.assertEqual(len(monday), 1)
        self.assertEqual(int(monday[0][21:40]), 800)

    def test_three_identical_entries_and_km_move_creating_duplicates(self):
        t = make_template({9: [("90000001", 2, 0, "x")] * 3 + [("90000001", 2, 0, "x")],
                           10: [("90000002", 2, 0, ""), ("90000001", 3, 0, ""), ("90000001", 3, 107, "")],
                           11: [("90000001", 8, 0, "")], 12: [("90000001", 8, 0, "")],
                           13: [("90000001", 8, 0, "")]}, self.tmp.name)
        recs, days = self.week(t, D(2026, 3, 21))
        self.assertEqual([(int(r[21:40]), int(r[81:91])) for r in days["20260323"]], [(800, 0)])
        # km moved to entry 1 makes the two 3 h entries identical: they merge into 6 h
        self.assertEqual([(int(r[21:40]), int(r[81:91])) for r in days["20260324"]],
                         [(200, 107), (600, 0)])
        self.assertEqual(tg.rule_violations(tg.TicsFile(None, "", recs, "")), [])

    def test_hours_are_spread_in_proportion_in_whole_hours(self):
        # 6 + 3 + 2 = 11 h -> 8 h: exact 4.36 / 2.18 / 1.45, largest remainder gives the spare hour to the third
        t = make_template({9: [("90000001", 6, 108, "a"), ("90000002", 3, 0, "b"), ("90000003", 2, 0, "c")],
                           10: [("90000001", 8, 0, "")], 11: [("90000001", 8, 0, "")],
                           12: [("90000001", 8, 0, "")], 13: [("90000001", 8, 0, "")]}, self.tmp.name)
        _, days = self.week(t, D(2026, 3, 21))
        monday = days["20260323"]
        self.assertEqual([(r[40:64].strip(), int(r[21:40])) for r in monday],
                         [("90000001", 400), ("90000002", 200), ("90000003", 200)])
        self.assertEqual(int(monday[0][81:91]), 108)

    def test_fractional_hours_become_whole_hours(self):
        t = make_template({9: [("90000001", 2.5, 108, "a"), ("90000002", 5.5, 0, "b")],
                           10: [("90000001", 8, 0, "")], 11: [("90000001", 8, 0, "")],
                           12: [("90000001", 8, 0, "")], 13: [("90000001", 8, 0, "")]}, self.tmp.name)
        recs, days = self.week(t, D(2026, 3, 21))
        self.assertEqual([int(r[21:40]) for r in days["20260323"]], [300, 500])   # tie: earlier entry first
        self.assertTrue(all(int(r[21:40]) % 100 == 0 for r in recs))

    def test_entries_that_round_to_zero_are_dropped(self):
        # 12 entries of 1 h = 12 h -> 8 h: eight entries of 1 h remain, the first eight (ties: earlier first)
        entries = [("9000%04d" % i, 1, 0, "e%d" % i) for i in range(12)]
        t = make_template({9: entries, 10: [("90000001", 8, 0, "")], 11: [("90000001", 8, 0, "")],
                           12: [("90000001", 8, 0, "")], 13: [("90000001", 8, 0, "")]}, self.tmp.name)
        _, days = self.week(t, D(2026, 3, 21))
        monday = days["20260323"]
        self.assertEqual(len(monday), 8)
        self.assertEqual([r[40:64].strip() for r in monday], [e[0] for e in entries[:8]])
        self.assertTrue(all(int(r[21:40]) == 100 for r in monday))

    def test_only_one_entry_with_kilometres_per_day(self):
        t = make_template({9: [("90000001", 2, 107, "a"), ("90000002", 2, 107, "b"), ("90000003", 4, 290, "c")],
                           10: [("90000001", 8, 0, "")], 11: [("90000001", 8, 0, "")],
                           12: [("90000001", 8, 0, "")], 13: [("90000001", 8, 0, "")]}, self.tmp.name)
        _, days = self.week(t, D(2026, 3, 21))
        self.assertEqual([int(r[81:91]) for r in days["20260323"]], [107, 0, 0])


class Generation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)
        self.template = tg.read_ticsfile(EXAMPLE)

    def test_example_is_valid(self):
        self.assertEqual(self.template.employee_id, "01234567")
        self.assertEqual(len(self.template.tb_records), 9)
        self.assertEqual(tg.rule_violations(self.template), [])

    def test_same_week_regenerates_identical_file(self):
        for apply_rules in (True, False):      # the example already follows all rules
            content = tg.render(self.template, self.template.start, self.template.end,
                                self.template.run_time, apply_rules).encode(tg.ENCODING)
            self.assertEqual(content, EXAMPLE.read_bytes())

    def test_series_up_to_full_week_of_end_date(self):
        files = tg.generate(self.template, D(2026, 3, 31), out_dir=self.out)
        self.assertEqual([p.name for p in files],
                         ["01234567.W11", "01234567.W12", "01234567.W13"])
        last = tg.read_ticsfile(files[-1])
        self.assertEqual((last.start, last.end), (D(2026, 3, 28), D(2026, 4, 3)))
        self.assertEqual(last.header[105:113], "20260403")
        dates = [r[13:21] for r in last.tb_records]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(dates[0], "20260330")
        self.assertEqual(dates[-1], "20260403")
        for rec, old in zip(last.tb_records, self.template.tb_records):
            self.assertEqual(rec[:13] + rec[21:], old[:13] + old[21:])   # only the date changes
        raw = files[-1].read_bytes()
        self.assertTrue(raw.endswith(b"\r\n") and not raw.endswith(b"\r\n\r\n"))

    def test_existing_files_are_kept_unless_forced(self):
        tg.generate(self.template, D(2026, 3, 20), out_dir=self.out)
        target = self.out / "2026" / "01234567.W11"
        target.write_bytes(b"changed")
        tg.generate(self.template, D(2026, 3, 20), out_dir=self.out)
        self.assertEqual(target.read_bytes(), b"changed")
        tg.generate(self.template, D(2026, 3, 20), out_dir=self.out, force=True)
        self.assertNotEqual(target.read_bytes(), b"changed")

    def test_year_transitions(self):
        # (start of the first generated week, expected (year folder, file name) sequence)
        cases = [
            (D(2025, 12, 20), ["2025/01234567.W51", "2025/01234567.W52",    # real: W52 -> W01
                               "2026/01234567.W01", "2026/01234567.W02"]),
            (D(2024, 12, 21), ["2024/01234567.W52", "2024/01234567.W53",    # real: 53-week year
                               "2025/01234567.W01", "2025/01234567.W02"]),
            (D(2023, 12, 23), ["2023/01234567.W52", "2024/01234567.W01"]),  # real: W01 starts in December
            (D(2026, 12, 19), ["2026/01234567.W51", "2026/01234567.W52",    # 2026 has 52 weeks
                               "2027/01234567.W01"]),
        ]
        for first, expected in cases:
            with self.subTest(first=first):
                out = self.out / first.isoformat()
                last_sat = first + dt.timedelta(days=7 * (len(expected) - 1))
                files = tg.generate(self.template, last_sat, start=first, out_dir=out)
                self.assertEqual([p.relative_to(out).as_posix() for p in files], expected)
                periods = [tg.read_ticsfile(p) for p in files]
                for a, b in zip(periods, periods[1:]):
                    self.assertEqual(b.start, a.end + dt.timedelta(days=1))

    def test_end_date_inside_template_week_is_an_error(self):
        with self.assertRaises(tg.TicsError):
            tg.generate(self.template, D(2026, 3, 12), out_dir=self.out)

    def test_employee_id_lookup_picks_newest(self):
        tg.generate(self.template, D(2026, 3, 31), out_dir=self.out)
        found = tg.find_latest("1234567", self.out)
        self.assertEqual(found.path.name, "01234567.W13")

    def test_older_copy_of_same_week_does_not_win(self):
        files = tg.generate(self.template, D(2026, 3, 20), out_dir=self.out)
        old = self.out / "2026" / "old"
        old.mkdir()
        (old / "01234567.W11").write_bytes(files[0].read_bytes())
        self.assertEqual(tg.find_latest("1234567", self.out).path, files[0])

    def test_excluded_codes_are_detected(self):
        self.assertEqual(tg.excluded_in(self.template), {})
        for code, meaning in (("9020", "general sick leave"), ("9061", "unassigned time"),
                              ("9002", "training"), ("9003", "training")):
            with self.subTest(code=code):
                rec = self.template.tb_records[0][:40] + code.ljust(24) + self.template.tb_records[0][64:]
                template = tg.TicsFile(None, self.template.header, [rec], self.template.footer)
                self.assertEqual(tg.excluded_in(template), {code: meaning})

    def test_cli_with_employee_id(self):
        tg.generate(self.template, D(2026, 3, 20), out_dir=self.out / "in")
        rc = tg.main(["--employee-id", "1234567", "--dir", str(self.out / "in"),
                      "--end", "31-03-2026", "--out", str(self.out / "out")])
        self.assertEqual(rc, 0)
        self.assertTrue((self.out / "out" / "2026" / "01234567.W13").exists())

    def test_invalid_template_is_rejected(self):
        bad = self.out / "01234567.W20"
        bad.write_bytes(b"DK short\r\nEK short\r\n")
        with self.assertRaises(tg.TicsError):
            tg.read_ticsfile(bad)


class WebApi(unittest.TestCase):
    """The glue used by the web page: strings in, JSON text out."""

    def run_api(self, end, content=None, name="01234567.W10"):
        content = EXAMPLE.read_bytes().decode(tg.ENCODING) if content is None else content
        return json.loads(web_api.run(content, name, end))

    def test_files_and_download_content(self):
        r = self.run_api("2026-04-08")
        self.assertTrue(r["ok"])
        self.assertEqual([f["name"] for f in r["files"]],
                         ["01234567.W11", "01234567.W12", "01234567.W13", "01234567.W14"])
        self.assertEqual(r["template"]["start"], "2026-03-07")
        w14 = r["files"][-1]
        self.assertEqual([h["name"] for h in w14["holidays"]], ["Easter Monday"])
        template = tg.read_ticsfile(EXAMPLE)
        expected = tg.render(template, D(2026, 4, 4), D(2026, 4, 10), template.run_time)
        self.assertEqual(w14["content"], expected)           # same text as the command line writes

    def test_errors_are_returned_not_raised(self):
        self.assertFalse(self.run_api("2026-03-10")["ok"])                  # already covered
        self.assertFalse(self.run_api("31/03/2026")["ok"])                  # bad date
        self.assertFalse(self.run_api("2026-03-31", content="nonsense")["ok"])


if __name__ == "__main__":
    unittest.main()
