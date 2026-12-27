# A3 · Historische Sportlink-proef

CKC accepteerde A3 op 24 december 2026. De proef toonde aan dat één interactieve aanmelding in Chrome volstond om vijf Sportlink-exports achtereenvolgens op te halen, de bestanden te controleren en af te melden. Zie de [acceptatiereconstructie](ACCEPTATIE.md) en [het A4-ontwerp](../../DVK-A4-ontwerp.md) (§§ A4.0 en A4.2.3).

Deze code is geen operationeel ondersteunde DVK-gebruikersfunctie. A4 verzorgt de integratie afzonderlijk. Dit archief bewaart de drie modules byte voor byte, inclusief de lokale W2-koppeling en de proefvoorziening voor herhalen na fouten. A3 stelde zoekfilters in. Onafhankelijkheid van opgeslagen kolomkeuzes is daarmee niet bewezen.

## Integriteit controleren

Voer vanuit deze archiefdirectory `shasum -a 256 -c SHA256SUMS` uit. Deze controle start de proef niet.

## Historische omgeving

De proef gebruikte macOS met Python 3.13.15, Playwright 1.66.1, Greenlet 3.5.6 en Google Chrome 159.0.8154.58. De historische opstelling had de volgende relatieve structuur.

```text
werkruimte/
├── DVK-RPA-A3/
│   ├── .venv/
│   ├── proefcode/
│   │   ├── a3.py
│   │   ├── reeks.py
│   │   └── leden_auto.py
│   └── technische-resultaten/
└── w2/
    └── code/Prototype/dvk/
```

Voor reconstructie hoort een afzonderlijke checkout van [W2 op e49bddd83c6e25f842956530e598bf64b9f60da5](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/tree/e49bddd83c6e25f842956530e598bf64b9f60da5) onder `werkruimte/w2/`. De map `proefcode/` hoort met dezelfde inhoud onder de naastgelegen map `DVK-RPA-A3/`. Gebruik hiervoor een geïsoleerde reconstructieomgeving. Het archief bevat geen tweede W2-kopie, browser, virtuele omgeving of uitvoergegevens.

Het oorspronkelijke startcommando vanuit `DVK-RPA-A3/` was `.venv/bin/python -IB proefcode/a3.py`.

**Waarschuwing:** een nieuwe uitvoering kan het oorspronkelijke lokale logboek `technische-resultaten/a3.txt` overschrijven. De proef vereist een schrijfbare map `technische-resultaten/`, een schrijfbare persoonlijke map `Downloads/` en ruimte voor tijdelijke browserdownloads en een tijdelijke exportset. Het bestand `opnieuw` in de resultatenmap was een tijdelijk signaal voor de proefleider.

Verder vereist de proef een grafische sessie, de Playwright-driver, het geïnstalleerde Chrome-kanaal, tijdzonegegevens voor `Europe/Amsterdam`, netwerktoegang en één handmatige aanmelding met de juiste Sportlink-rechten. Schermstructuur, rechten, exportinstellingen en beschikbare browserversies kunnen veranderen. Een identieke uitvoering tegen Sportlink kan dus niet worden gegarandeerd. Tijdens A4.4.1 is de historische proef niet opnieuw uitgevoerd.

## Afhankelijkheden

- `a3.py` importeert `leden_auto.py`, beheert Playwright en Chrome en laadt `reeks.py` met `run_path()`.
- `leden_auto.py` voegt het naastgelegen `w2/code/Prototype` toe aan het importpad. Het levert onder meer navigatie, wachtfuncties en technische meldingen.
- `reeks.py` gebruikt die helpers voor de exportreeks en de afmelding.

De directe W2-imports onder `dvk/` zijn `sportlink_exports.py` (EXPORT_FILENAMES), `duty_control_presenter.py` (validate_export_bytes), `no_show.py` (season_id) en `export_set.py` (possible_assignments).

De statische importanalyse vond daarnaast `__init__.py`, `engine.py`, `rules.py`, `model.py`, `real_data_import.py`, `football_participation.py`, `duty_control_selection.py`, `vrijwilligers_adapter.py` en `workstream_model.py`. De volledige W2-commit is de reconstructiebasis. De lijst is niet als minimaal zelfstandig pakket beproefd.
