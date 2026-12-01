# tics-gen

*(English version: [README.md](README.md))*

Genereer wekelijkse TICS-urenbestanden (SAP) op basis van een eerder bestand.

Elke week wordt opgebouwd uit het nieuwste bekende bestand (de template) volgens vaste regels: 8 hele uren per
werkdag en 40 per week, niets in het weekend, Nederlandse feestdagen geboekt als één entry van 8 uur op
code `9015`, geen afwezigheid, unassigned time of training, kilometers op één entry per dag (de eerste),
en geen identieke entries. Deze generatieregels zijn praktische keuzes en niet per se de regels voor het invoeren
van tijd in tics. Ze staan in [docs/TICS_FORMAT.nl.md](docs/TICS_FORMAT.nl.md#gegenereerde-weken-regels).
De indeling van het bestand is beschreven in [docs/TICS_FORMAT.nl.md](docs/TICS_FORMAT.nl.md)
(Engels: [docs/TICS_FORMAT.md](docs/TICS_FORMAT.md)).

Python 3.8+, alleen de standaardbibliotheek.

## Waar de ticsbestanden staan

Op een pc staan de ticsbestanden in `C:\tics\`, meestal met een submap per jaar (`C:\tics\2026\`).
`--employee-id` zoekt in `C:\tics\` (inclusief submappen) naar het nieuwste bestand van die medewerker, tenzij je met
`--dir` een andere map opgeeft.

## Gebruik

Vanaf een medewerker-id (het nieuwste bestand voor dat id onder `C:\tics\` is de template):

```
python tics_gen.py --employee-id 1234567 --end 31-03-2026
```

Vanaf een templatebestand:

```
python tics_gen.py --template examples/01234567.W10 --end 2026-03-31
```

Beide schrijven één bestand per ontbrekende week, beginnend na de week van de template, tot en met de
**volle week (zaterdag t/m vrijdag) waarin de einddatum valt**. In het voorbeeld hierboven zijn dat
`W11`, `W12` en `W13` (de laatste beslaat 2026-03-28 t/m 2026-04-03), weggeschreven naar `out/2026/`.

| Optie | Betekenis |
|---|---|
| `--end DATUM` | verplicht; `JJJJ-MM-DD`, `JJJJMMDD` of `DD-MM-JJJJ` |
| `--start DATUM` | eerste te dekken datum (standaard: de week na de template) |
| `--dir MAP` | bij `--employee-id`: waar naar templatebestanden gezocht wordt (standaard `C:\tics`) |
| `--out MAP` | uitvoermap (standaard `./out`); bestanden komen in submappen per jaar |
| `--flat` | geen submappen per jaar |
| `--force` | bestaande bestanden overschrijven (standaard: overslaan) |
| `--dry-run` | alleen tonen wat er geschreven zou worden |
| `--run-time UU:MM:SS` | tijd in header/footer (standaard die van de template, of `now`) |

De aanmaakdatum in header en footer is altijd de vrijdag van de gegenereerde week.

## Webpagina (zonder installatie)

`web/index.html` is een pagina waar je je laatste ticsbestand en een einddatum kiest, en de gegenereerde bestanden
terugkrijgt als lijst met een downloadlink per bestand. De pagina draait dezelfde `tics_gen.py` in de browser
([Pyodide](https://pyodide.org)), dus **het bestand wordt nooit geüpload**: het blijft op je computer.
De pagina laadt Pyodide (ongeveer 10 MB) de eerste keer van `cdn.jsdelivr.net`. De interface is Nederlands en Engels.
Zoeken op medewerker-id kan in de browser niet, omdat een webpagina je mappen niet mag lezen: je kiest het bestand zelf.

Zelf proberen op je eigen computer:

```
python web/build_site.py
python -m http.server -d _site
```

en open http://localhost:8000.

### Publiceren met GitHub Pages

1. Maak een repository op GitHub en push deze map ernaartoe (branch `main`).
2. Ga in de repository naar **Settings > Pages** en kies **Source: GitHub Actions**.
3. De workflow in `.github/workflows/pages.yml` draait de tests, bouwt de pagina en publiceert die bij elke push.
   Het adres staat in de workflow-run, meestal `https://<jouw-account>.github.io/<repository>/`.

De repository en de pagina zijn openbaar. In de repository staan alleen de fictieve voorbeelden.

## Tests

```
python -m unittest discover -s tests -v
```

## Privacy

De voorbeelden gebruiken een fictief medewerker-id (`01234567`), een fictieve naam en fictieve projecten. `.gitignore`
blokkeert echte `*.Wnn`-bestanden buiten `examples/`. Controleer elk bestand dat je toevoegt voordat je publiceert: naast
id en naam kunnen ook het opmerkingenveld en de projectnummers vertrouwelijk zijn.

## Let op

De uitvoer is een projectie van de template, geen vastlegging van daadwerkelijk gewerkte uren. Ik moet nu
natuurlijk zeggen: Controleer ze voordat je ze verstuurt. Maar dat is natuurlijk niet nodig want dit is natuurlijk
alleen voor het genereren van testdata. Ofzo.
