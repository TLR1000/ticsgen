# tics-gen

*(Nederlandstalige versie: [README.nl.md](README.nl.md))*

Generate weekly TICS time-sheet upload files (SAP) from an earlier file.

Each week is built from the newest known file (the template) under fixed rules: 8 whole hours per
weekday and 40 per week, nothing in the weekend, Dutch public holidays booked as one 8 hour entry on
code `9015`, no absence, unassigned time or training codes, kilometres on one entry per day (the first),
and no identical entries. These generation rules are practical choices, not necessarily the rules of entering
time in tics. They are listed in [docs/TICS_FORMAT.md](docs/TICS_FORMAT.md#generated-weeks-rules).
The file layout is documented in [docs/TICS_FORMAT.md](docs/TICS_FORMAT.md)
(Dutch: [docs/TICS_FORMAT.nl.md](docs/TICS_FORMAT.nl.md)).

Python 3.8+, standard library only.

## Where the tics files are

On a PC the tics files are in `C:\tics\`, usually with a subfolder per year (`C:\tics\2026\`).
`--employee-id` searches `C:\tics\` (including subfolders) for the newest file of that employee unless you give
another folder with `--dir`.

## Usage

From an employee id (the newest file for that id below `C:\tics\` is the template):

```
python tics_gen.py --employee-id 1234567 --end 31-03-2026
```

From a template file:

```
python tics_gen.py --template examples/01234567.W10 --end 2026-03-31
```

Both write one file per missing week, starting after the template's week, up to and including the
**full week (Saturday..Friday) that contains the end date**. For the example above that is
`W11`, `W12` and `W13` (the last covering 2026-03-28 .. 2026-04-03), written to `out/2026/`.

| Option | Meaning |
|---|---|
| `--end DATE` | required; `YYYY-MM-DD`, `YYYYMMDD` or `DD-MM-YYYY` |
| `--start DATE` | first date to cover (default: the week after the template) |
| `--dir DIR` | with `--employee-id`: where to look for template files (default `C:\tics`) |
| `--out DIR` | output folder (default `./out`); files go in `<year>/` subfolders |
| `--flat` | no year subfolders |
| `--force` | overwrite existing files (default: skip them) |
| `--dry-run` | only show what would be written |
| `--run-time HH:MM:SS` | time written in header/footer (default: the template's, or `now`) |

The run date in header and footer is always the Friday of the generated week.

## Web page (no installation)

`web/index.html` is a page where you choose your latest tics file and an end date, and get the generated
files as a list with a download link per file. It runs the same `tics_gen.py` in the browser
([Pyodide](https://pyodide.org)), so **the file is never uploaded**: it stays on your computer.
The page loads Pyodide (about 10 MB) from `cdn.jsdelivr.net` the first time. The interface is in Dutch and English.
There is no search by employee id in the browser, because a web page cannot read your folders: you choose the file yourself.

Try it on your own computer:

```
python web/build_site.py
python -m http.server -d _site
```

and open http://localhost:8000.

### Publish it with GitHub Pages

1. Create a repository on GitHub and push this folder to it (branch `main`).
2. In the repository, go to **Settings > Pages** and choose **Source: GitHub Actions**.
3. The workflow in `.github/workflows/pages.yml` runs the tests, builds the page and publishes it on every push.
   The address is shown in the workflow run, usually `https://<your-account>.github.io/<repository>/`.

The repository and the page are public. Only the fictitious examples are in the repository.

## Tests

```
python -m unittest discover -s tests -v
```

## Privacy

The examples use a fictitious employee id (`01234567`), name and projects. `.gitignore` blocks real
`*.Wnn` files outside `examples/`. Check any file you add before publishing it: besides the id and
name, the comment field and project numbers may be confidential.

## Note

The output is a projection of the template, not a record of hours actually worked. I'm obliged to say:
Check them before you send them. But of course that's not necessary, because this is of course only for
generating test data. Or something.
