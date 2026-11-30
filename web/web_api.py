"""Glue between the web page (Pyodide) and tics_gen.

Everything crosses the JavaScript/Python border as plain strings: the uploaded
file as text with one character per byte (Latin-1), the result as JSON text.
"""
import argparse
import json

import tics_gen as tg


def run(content, name, end):
    """Generate the missing weeks for the uploaded template.

    content: the uploaded file, one character per byte; name: its file name;
    end: end date as YYYY-MM-DD. Returns JSON text: {"ok": true, ...} or
    {"ok": false, "error": "..."}.
    """
    try:
        template = tg.parse_ticsfile(content.encode(tg.ENCODING), name)
        files = tg.generate_files(template, tg.parse_date(end))
    except (tg.TicsError, ValueError, argparse.ArgumentTypeError) as exc:
        return json.dumps({"ok": False, "error": str(exc)})
    out = []
    for gf in files:
        holidays = {}
        for year in {gf.start.year, gf.end.year}:
            holidays.update(tg.nl_holidays(year))
        out.append({
            "name": gf.name, "year": gf.year, "week": gf.week,
            "start": gf.start.isoformat(), "end": gf.end.isoformat(),
            "holidays": [{"date": d.isoformat(), "name": holidays[d]}
                         for d in sorted(holidays) if gf.start <= d <= gf.end and d.weekday() < 5],
            "content": gf.content,
        })
    return json.dumps({
        "ok": True,
        "template": {"name": name, "start": template.start.isoformat(), "end": template.end.isoformat()},
        "notes": tg.template_notes(template),
        "files": out,
    })
