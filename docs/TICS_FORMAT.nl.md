# TICS-bestandsformaat

*(English version: [TICS_FORMAT.md](TICS_FORMAT.md))*

Een TICS-bestand is het wekelijkse urenbestand dat naar SAP wordt geüpload: één bestand per medewerker per week.
Het is een tekstbestand met vaste kolombreedtes, één byte per teken (gelezen en geschreven als Latin-1), met drie soorten records.

## Bestand

| Onderdeel | Regel |
|---|---|
| Bestandsnaam | `<medewerker-id, 8 cijfers>.W<week, 2 cijfers>`, bijv. `01234567.W10` (geen andere extensie dan `.Wnn`) |
| Regeleinde | `CRLF` na elk record, ook na het laatste. Geen extra leeg record aan het eind. |
| Volgorde | `DK`-header, dan `TB`-records op datum, dan `EK`-footer |
| Records | precies één `DK`, nul of meer `TB`, precies één `EK` |
| Standaardlocatie | Op een pc staan de ticsbestanden in `C:\tics\` (meestal met een submap per jaar, bijv. `C:\tics\2026\`). `tics_gen.py` zoekt daar naar templates, tenzij `--dir` iets anders aangeeft. |

## Periode en weeknummer

Een bestand beslaat een periode van 7 dagen, **van zaterdag t/m vrijdag**.

* De begindatum (zaterdag) staat in de header op offset 14, de einddatum (vrijdag) op offset 22.
* **Weeknummering:** uit reverse engineering blijkt dat de ISO-regel gebruikt wordt, met zaterdag als eerste dag van
  de week: **week 1 is de week (zaterdag t/m vrijdag) die 4 januari bevat.** De `<week>` in het bestand telt vanaf daar,
  en de jaarmap is het jaar waarvan week 1 de telling bepaalt.
  Het is *niet* het ISO-weeknummer van de zaterdag (dat komt maar in sommige jaren overeen, bijv. 2025-2026).
* Een jaar heeft dus 52 of 53 weken, en week 1 kan in december van het vorige jaar beginnen
  (`W01` van 2024 begint op 2023-12-30). 2024 heeft een `W53`; de eerstvolgende `W01` begint dan op 2025-01-04.
* Een boeking valt nooit buiten de periode van zijn bestand.
* Een reeks bestanden kan gaten hebben, maar bestandsnamen en perioden volgen altijd bovenstaande regel.

Voorbeelden:

| Bestand | Periode | Opmerking |
|---|---|---|
| 2021 `W01` | 2021-01-02 .. 2021-01-08 | 4 jan is een maandag |
| 2022 `W01` | 2022-01-01 .. 2022-01-07 | |
| 2024 `W01` | 2023-12-30 .. 2024-01-05 | begint in het vorige jaar, map `2024` |
| 2024 `W53` | 2024-12-28 .. 2025-01-03 | jaar met 53 weken |
| 2025 `W01` | 2025-01-04 .. 2025-01-10 | 4 jan is een zaterdag |
| 2026 `W01` | 2026-01-03 .. 2026-01-09 | |
| 2026 `W13` | 2026-03-28 .. 2026-04-03 | de volle week waarin 31 maart 2026 valt |

## Records

Alle offsets zijn **0-gebaseerd en exclusief het einde** (gelijk aan Python-slices). Lengtes zijn exclusief het regeleinde. Alle datums zijn `JJJJMMDD`.

### Header `DK` en footer `EK` (135 tekens)

De footer is identiek aan de header, behalve de eerste twee tekens.

| Offset | Lengte | Inhoud | Voorbeeld |
|---|---|---|---|
| 0:2 | 2 | recordtype: `DK` (header) of `EK` (footer) | `DK` |
| 2:10 | 8 | medewerker-id, met voorloopnullen | `01234567` |
| 10:13 | 3 | constante `000` | `000` |
| 13:14 | 1 | constante `W` | `W` |
| 14:22 | 8 | begin van de periode (zaterdag) | `20260307` |
| 22:30 | 8 | einde van de periode (vrijdag) | `20260313` |
| 30:55 | 25 | spaties | |
| 55:80 | 25 | achternaam, links uitgelijnd, aangevuld met spaties | `Doe` |
| 80:105 | 25 | voornaam, links uitgelijnd, aangevuld met spaties | `Jane` |
| 105:119 | 14 | aanmaakmoment `JJJJMMDDUUMMSS`: wanneer het bestand gemaakt is | `20260313160000` |
| 119:123 | 4 | formaatversie, constante `2.55` | `2.55` |
| 123:125 | 2 | spaties | |
| 125:133 | 8 | constante `TimeCard` | `TimeCard` |
| 133:135 | 2 | spaties | |

Het aanmaakmoment is informatief. Uit reverse engineering blijkt dat het meestal later valt dan de vrijdag van de
periode, soms op die vrijdag en af en toe eerder. Het is gelijk in header en footer, behalve dat de footer soms
precies één seconde later is.

### Tijdboeking `TB` (361 tekens)

| Offset | Lengte | Inhoud | Voorbeeld |
|---|---|---|---|
| 0:2 | 2 | recordtype `TB` | `TB` |
| 2:10 | 8 | medewerker-id (gelijk aan de header) | `01234567` |
| 10:13 | 3 | constante `000` | `000` |
| 13:21 | 8 | boekingsdatum, binnen de periode van de header | `20260310` |
| 21:40 | 19 | uren x 100, geheel getal met voorloopnullen (`250` = 2,5 u, `800` = 8 u) | `0000000000000000800` |
| 40:64 | 24 | project / code, links uitgelijnd, aangevuld met spaties | `90000001` |
| 64:70 | 6 | codeveld. Waarden die voorkomen: `0000  ` (veruit het meest), `  00  `, alleen spaties (bij de korte 4-cijferige codes), `000000`, `000001`, `000009`. Betekenis onbekend, ongewijzigd overnemen | `0000  ` |
| 70:81 | 11 | spaties | |
| 81:91 | 10 | numerieke code met voorloopnullen. Meestal `0000000000`; andere waarden (bijv. `0000000108`) komen voor. Betekenis niet gedocumenteerd, ongewijzigd overnemen | `0000000000` |
| 91:92 | 1 | spatie | |
| 92:102 | 10 | `0000000000` (altijd nul) | `0000000000` |
| 102:141 | 39 | spaties | |
| 141:144 | 3 | constante `001` | `001` |
| 144:149 | 5 | spaties | |
| 149:361 | 212 | vrije tekst (opmerking), links uitgelijnd, aangevuld met spaties (opmerkingen tot 66 tekens komen voor) | `Status call` |

### Projectveld (40:64)

Het soort boeking volgt uit de code:

| Code | Soort |
|---|---|
| 8 cijfers beginnend met `3` (bijv. `30000001`) | factureerbaar project |
| 7 cijfers beginnend met `9`, met of zonder voorloopnul (`9000001` / `09000001`) | intern project |
| `9010` | annual leave (vakantie) |
| `9011` | special leave (bijzonder verlof) |
| `9015` | public holiday (feestdag) |
| `9020` | general sick leave (ziekte) |
| `9022` | doctor visit (doktersbezoek) |
| `9061` | unassigned time (niet toegewezen tijd) |
| `9063` | internal meetings (interne meetings) |
| `9002` | training (opleiding) |
| `9003` | training (opleiding) |

De 4-cijferige codes hebben een codeveld (64:70) met alleen spaties.

**`9015` is public holiday.** Uit reverse engineering blijkt dat het alleen als precies 8 u op Nederlandse feestdagen
wordt geboekt (paasmaandag, Koningsdag, Hemelvaartsdag, Tweede Pinksterdag, eerste en tweede kerstdag, nieuwjaarsdag,
in sommige jaren Bevrijdingsdag). Vakantie (annual leave) is `9010`.

De code zelf staat in de eerste 8 posities (40:48). Eén bijzonderheid komt voor: er staat
dezelfde 8-cijferige factureerbare code twee keer in het veld, gescheiden door een spatie
(`30000002 30000002`). De code volgt de bovenstaande regels (de eerste 8 tekens zijn het project); de herhaling
lijkt een invoerartefact (oorzaak onbekend). Het past in de 24 posities en wordt ongewijzigd overgenomen.
Classificeer een record op het eerste woord van het veld, niet op de lengte van het hele veld.

Uren: de waarden zijn vrijwel altijd hele en halve uren, maar `0,5`, `1,5`, `6,5` en `7,5`
komen ook voor, vandaar dat het veld in honderdsten van uren is.

Codering: één byte per teken. Niet-ASCII-tekens zijn zeldzaam (bijvoorbeeld `0xFC`, ü, in een
opmerking). De tool leest en schrijft de bytes ongewijzigd (Latin-1), wat ook voor Windows-1252 klopt.

Een dag kan meerdere `TB`-records hebben, ook voor hetzelfde project. Dagtotalen worden niet opgeslagen.

## Volledig voorbeeld

`examples/01234567.W10` (fictieve medewerker):

```
DK01234567000W2026030720260313                         Doe                      Jane                     202603131600002.55  TimeCard  
TB0123456700020260309000000000000000040090000001                0000             0000000000 0000000000                                       001     Planning
TB0123456700020260309000000000000000040090000002                0000             0000000000 0000000000                                       001
...
EK01234567000W2026030720260313                         Doe                      Jane                     202603131600002.55  TimeCard  
```

## Wat reverse engineering laat zien

* Vrijwel elke week heeft boekingen op alle vijf werkdagen maandag t/m vrijdag (een week met vier werkdagen komt voor).
  Weekendboekingen zijn zeldzaam.
* Records staan binnen een bestand altijd op datum.
* Een dagtotaal is meestal 8 u; andere totalen liggen tussen 1 en 18 u.
* Een weektotaal is minstens 40 u, en meestal precies 40 u.
* Bestanden verschillen van week tot week. De verdeling over projecten, uren en opmerkingen is gebruikersinvoer en niet
  af te leiden uit eerdere bestanden.

## Invoerregels in tics

Regels voor het invoeren van tijd in tics:

* **Kilometers** (offset 81:91) worden ingevuld op de **eerste entry van een dag**.
* Een dag mag meerdere entries met **dezelfde code** hebben, mits minstens één onderdeel verschilt:
  uren, codeveld, kilometers of opmerking. Entries die in elk onderdeel identiek zijn, mogen niet.

Uit reverse engineering blijkt dat beide regels gelden in de recente bestanden (vanaf 2025 `W50`). Oudere bestanden
overtreden ze regelmatig: kilometers op een latere entry en identieke entries komen voor.

Twee andere dingen zijn zichtbaar in de recente bestanden (vanaf 2025 `W42`), maar zijn waarnemingen en geen bekende
tics-regels: er komen alleen hele uren voor, en maar één entry per dag heeft kilometers. Oudere bestanden hebben dagen met
decimalen in de uren en dagen met kilometers op meerdere entries.

## Gegenereerde weken: regels

`tics_gen.py` bouwt elke ontbrekende week op uit het nieuwste bekende bestand (de template), onder deze regels.
**De generatieregels zijn praktische keuzes. Ze zijn niet per se gelijk aan de regels voor het invoeren van tijd in tics**
(vorige sectie); een gegenereerd bestand voldoet aan beide. De details onder "Hoe een dag wordt opgebouwd" zijn keuzes van de tool.

1. **8 uur per werkdag, 40 per week.** Maandag t/m vrijdag krijgen elk precies 8 uur.
2. **Niets in het weekend.** Weekendentries in de template worden niet overgenomen.
3. **Altijd hele uren.** Geen enkele entry heeft halve uren of andere decimalen.
4. **Feestdagen** worden correct geboekt: één enkele entry van 8 uur op code `9015`, zonder
   kilometers en zonder opmerking, en geen andere entry op die dag. De kalender is de Nederlandse
   (`nl_holidays` in het script, zie "Feestdagen 2026 en 2027" hieronder): nieuwjaarsdag, tweede paasdag,
   Koningsdag (26 april als 27 april een zondag is), Hemelvaartsdag, tweede pinksterdag, eerste en tweede kerstdag, en
   Bevrijdingsdag alleen in jaren deelbaar door 5. Goede Vrijdag staat op de officiële lijst, maar wordt niet als feestdag
   geboekt. Uit reverse engineering blijkt dat `9015` alleen op deze dagen wordt geboekt, en dat deze dagen
   op `9015` worden geboekt, met af en toe een uitzondering voor een feestdag waarop gewerkt is.
5. **Codes die nooit gegenereerd worden:** alle afwezigheid (`9010`, `9011`, `9020`, `9022`), `9061` (unassigned time)
   en training (`9002`, `9003`). `9015` komt alleen voor op feestdagen. Een templatedag met een van deze codes wordt
   niet overgenomen; er wordt dan een gewone dag van de template gebruikt.
6. **Kilometers op één entry per dag**, de eerste (praktisch: tics zelf eist alleen dat kilometers op de eerste
   entry staan), en **geen identieke entries** op een dag (een tics-regel).

### Feestdagen 2026 en 2027

Officiële feestdagen zoals gepubliceerd door de Rijksoverheid
([Wanneer zijn de officiële feestdagen in Nederland?](https://www.rijksoverheid.nl/documenten/vraag-en-antwoord/arbeidsovereenkomst-en-cao/officiele-feestdagen),
gelezen op 2026-11-30). De tool gebruikt deze data voor 2026 en 2027 (`OFFICIAL_HOLIDAYS` in `tics_gen.py`) en een berekening voor andere jaren.

| Feestdag | 2026 | 2027 | Geboekt op `9015` |
|---|---|---|---|
| Nieuwjaarsdag | do 1 jan | vr 1 jan | ja |
| Goede Vrijdag | vr 3 apr | vr 26 mrt | **nee**, zie hieronder |
| Eerste / tweede paasdag | 5 / 6 apr | 28 / 29 mrt | maandag ja (zondag is een weekenddag) |
| Koningsdag | ma 27 apr | di 27 apr | ja |
| Bevrijdingsdag | di 5 mei | wo 5 mei | **nee**, zie hieronder |
| Hemelvaartsdag | do 14 mei | do 6 mei | ja |
| Eerste / tweede pinksterdag | 24 / 25 mei | 16 / 17 mei | maandag ja (zondag is een weekenddag) |
| Eerste kerstdag | vr 25 dec | za 25 dec | 2026 ja, 2027 valt in het weekend |
| Tweede kerstdag | za 26 dec | zo 26 dec | valt in het weekend |

Goede Vrijdag en Bevrijdingsdag staan op de officiële lijst, maar dezelfde pagina zegt dat er geen wettelijk recht is op een
vrije dag op een officiële feestdag: de cao of arbeidsovereenkomst bepaalt dat. In de praktijk (zo blijkt uit reverse engineering) wordt Goede Vrijdag
als gewone werkdag geboekt en Bevrijdingsdag alleen in jaren deelbaar door 5 (2020, 2025); de tool volgt die praktijk.
Wil je Goede Vrijdag wel als feestdag boeken, verwijder dan `"Good Friday"` uit `NOT_BOOKED_HOLIDAYS` in `tics_gen.py`.

Hoe een dag wordt opgebouwd:

* De dag komt van de templatedag met **dezelfde weekdag**. Heeft de template voor die weekdag geen gewone dag
  (ontbreekt, weekend, of bevat een code uit regel 5), dan wordt de **eerste gewone dag van de template** gebruikt.
  Heeft de template helemaal geen gewone dag, dan stopt de tool met een foutmelding.
* De **8 uur worden evenredig verdeeld** over de entries van die dag, in hele uren: elke entry krijgt zijn deel van de 8 uur
  naar rato van zijn uren in de template, naar beneden afgerond; de resterende uren gaan naar de entries met de grootste rest
  (bij gelijkstand de eerdere entry). Entries die op 0 uur uitkomen, vervallen.
  Voorbeelden: 6 + 3 + 2 uur (11 u) wordt 4 + 2 + 2; 2,5 + 5,5 uur wordt 3 + 5; een dag van 10 uur op één code wordt 8.
  Een templatedag die al uit hele uren bestaat en op 8 uitkomt, blijft zoals hij is.
* **Kilometers:** de eerste kilometerwaarde die op de dag staat, komt op de eerste entry en wordt bij de andere entries gewist
  (waarden worden niet opgeteld).
* Entries die **identiek** worden, worden samengevoegd tot één entry (uren opgeteld).
* Al het overige (project, codeveld, opmerking) wordt ongewijzigd overgenomen.

Een template die al aan de regels voldoet (zoals een recent bestand) geeft dus weken die er alleen in de datums
van verschillen. Header en footer wijzigen alleen in de periode en het aanmaakmoment (de aanmaakdatum is de vrijdag van de week).
Bestandsnaam en map volgen de weeknummering hierboven. Omdat elke week uit dezelfde template komt, lijken gegenereerde weken
op elkaar (behalve waar een feestdag valt).

Getoetst door weken te genereren vanuit veel verschillende templates: elke gegenereerde week voldoet aan regel 1 t/m 6.
Een template die alleen uit uitgesloten codes bestaat, geeft een foutmelding.

De verdeling van uren over projecten blijft een aanname (een kopie van de template); het is niet wat de gebruiker
zelf zou hebben ingevoerd.
