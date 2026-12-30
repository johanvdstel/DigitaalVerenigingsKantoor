# DVK Prototype v0.5.0 — lokale installatie en techniek

## Actieve ontwikkelomgeving op macOS

Gebruik `~/Development/DVK` voor de actieve checkout vanaf gecontroleerd `main`, `~/Development/DVK-venv` voor Python en `~/Development/DVK-Data` voor de ingestelde exportmap en externe configuratie. De [vrijgegeven v0.5.0](../../README.md) blijft beschikbaar in `~/Development/DVK-v0.5.0` op poort 8765. Start ontwikkeling op een afzonderlijke localhost-poort vanuit de actieve checkout:

```sh
cd "$HOME/Development/DVK/code/Prototype"
"$HOME/Development/DVK-venv/bin/python" -m streamlit run streamlit_app.py --server.address 127.0.0.1 --server.port 8766
```

De app bewaart haar database naast `streamlit_app.py`. Een nieuwe checkout begint met een eigen database. Laat de externe exports en configuratie in hun bestaande map en houd invoer, lokale databases en geheimen buiten Git. Controleer in de app de actieve branch, commit en checkout voordat je een planning opent. Voor Windows gelden de afzonderlijke [pilotvoorwaarden](../../docs/windows-installatie-pilot.md).

De gewone CI verzamelt de volledige pytest-suite één keer. Het JUnit-rapport bevat het bewijs per test. De historische scenario-runners blijven aparte acceptatiestappen.


Voor dagelijks gebruik: [Gebruikershandleiding Ledendiensten](../../docs/gebruikershandleiding-ledendiensten.md). Voor de afzonderlijke Windows-proef: [Windows-installatie en pilot](../../docs/windows-installatie-pilot.md). Oudere onderdelen hieronder zijn gedateerde technische context.

**Geldende release:** [DVK Prototype v0.5.0](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/releases/tag/v0.5.0) is functioneel geaccepteerd. De tag wijst naar `e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f`. Nieuwe werkzaamheden vertrekken vanaf gecontroleerd `main`.

**Actuele v0.5-stand:** Iteratie 11 integraal functioneel geaccepteerd op 8 december 2026; PR #74 gemerged. Zie [actueel acceptatie- en werkingscontract](DVK-v0.5-iteratie-11-acceptatie.md). Onderstaande v0.4-beschrijving is historisch. Planner Dashboard, Databronnen en No-showmanagement zijn afzonderlijke functies; standaard nieuwe planning eerstvolgende kalenderweek. Externe configuratierevisies en opgeslagen broncontext zijn leidend.

---

**Historische documentatie / eerdere stand (geldt waar niet vervangen):**

**Status: functioneel geaccepteerd op 13 september 2026.**

Dit is het uitvoerbare prototype van het Digitaal Verenigingskantoor (DVK) voor de werkstroom Ledendiensten & Vrijwilligersbeleid. Prototype v0.4 bouwt voort op de volledig behouden v0.3-baseline en voegt read-only real-data-integratie toe.

De formele actuele baseline staat in [`BASELINE-v0.4.md`](BASELINE-v0.4.md). [`BASELINE-v0.3.md`](BASELINE-v0.3.md) blijft de historische en regressieve grondslag voor C01–C22, W01–W13 en I01/I02.

## v0.4 in één oogopslag

Prototype v0.4 voegt aan de bestaande v0.3-engine toe:

- real-data-import van leden-, functie-, commissie-, team- en urenfeiten;
- read-only Sportlink Programma-integratie voor wedstrijden;
- CKC ShiftCatalog als expliciete configuratiebron voor diensten en bezetting;
- read-only Sportlink Vrijwilligers-integratie voor concrete vrijwilligersregistraties;
- behoud en segmentering van afwijkende concrete dienstperioden;
- afleiding van staffing/open need;
- expliciete signalering van onbekende of ambigue taakcodes;
- provenance met onderscheid `SOURCE_FACT`, `CONFIGURATION` en `DERIVED`;
- integrale koppeling van echte-bronachtige data aan de bestaande kandidaat-, voorstel-, menselijke-beslissing- en assignmentketen.

De formele v0.4-regressiesuite telt **118 tests**, inclusief **3/3 R16–R18 geïntegreerde eindacceptatietests**. De post-acceptatie presentatierun is aanvullend en verandert het formele R01–R18-acceptatiecontract niet.

## Architectuur

```text
Bronnen
  ├── Sportlink/exportdata
  ├── Sportlink Programma API
  ├── Sportlink Vrijwilligers API
  └── CKC ShiftCatalog
          │
          ▼
      adapters
          │
          ▼
   normalisatie
          │
          ▼
canonieke DVK-objecten
          │
          ▼
 bestaande v0.3-engine
          │
          ├── taakplicht / urenpositie
          ├── kandidaatselectie
          ├── prioritering
          └── adviesplanning
          │
          ▼
 AssignmentProposal
          │
          ▼
 menselijke beslissing
     ├── afwijzen → geen mutatie
     └── goedkeuren
             │
             ▼
       DutyAssignment
             │
             ▼
        D omhoog, E omlaag
```

Kernprincipe blijft:

> **DVK-voorstel ≠ CKC-besluit.**

## v0.4 integratielagen

### Real-data import

`dvk/real_data_import.py` normaliseert echte CKC-exportfeiten naar canonieke DVK-objecten en legt provenance en datakwaliteitssignalen vast. Ontbrekende of ambigue informatie wordt niet stilzwijgend ingevuld.

### Sportlink Programma

`dvk/programma_client.py` verzorgt de read-only HTTP-toegang. `dvk/programma_adapter.py` vertaalt bronregels naar canonieke `Match`-objecten, inclusief `HOME/AWAY`, statusverwerking en provenance. Niet-operationele wedstrijden worden niet als normale kandidaatcontext gebruikt.

### ShiftCatalog

`dvk/shift_catalog.py` behandelt de CKC ShiftCatalog als `CONFIGURATION`. Taakcode is de natuurlijke sleutel. Minimumbezetting bepaalt de noodzakelijke staffing; maximumbezetting blijft afzonderlijke registratie-/planningscapaciteit.

### Sportlink Vrijwilligers

`dvk/vrijwilligers_client.py` en `dvk/vrijwilligers_adapter.py` verwerken concrete registraties read-only. Koppeling aan diensten gebeurt via taakcode en datum/tijd, niet via de naam van de vrijwilliger als sleutel.

Afwijkende concrete Sportlink-dienstperioden blijven volledig bronfeit. DVK mag daaruit planbare segmenten afleiden langs catalogusgrenzen en werkelijke randtijden, maar mag geen periode stilzwijgend weggooien of verzinnen.

### Staffing en taakcoderesolutie

`dvk/staffing.py` leidt bezetting en open behoefte af. Deze uitkomsten hebben provenance `DERIVED`.

`dvk/task_code_resolution.py` koppelt uitsluitend exacte, unieke taakcodes. Onbekende, afwijkende en ambigue codes worden expliciet gesignaleerd; DVK gokt of corrigeert niet stilzwijgend.

## Provenancecontract

v0.4 maakt het onderscheid expliciet:

- `SOURCE_FACT` — feiten uit Sportlink of andere brondata;
- `CONFIGURATION` — CKC-inrichting, zoals ShiftCatalog;
- `DERIVED` — door DVK berekende uitkomsten, zoals staffing/open need.

Dit voorkomt dat een DVK-afleiding later ten onrechte als bronfeit wordt behandeld.

## Acceptatiebasis

De actuele regressiebasis bestaat uit:

- **C01–C22** — geaccepteerde v0.2-masterset;
- **W01–W13** — geaccepteerde v0.3-werkstroomcases;
- **I01/I02** — import- en UI/enginecontract uit v0.3;
- **R01–R18** — v0.4 real-data- en integratieacceptatie.

De v0.4-stappen zijn functioneel geaccepteerd als:

1. R01–R09 — real-data-import;
2. R10–R11 — Sportlink Programma;
3. R12 — ShiftCatalog;
4. R13/R13b — Sportlink Vrijwilligers en afwijkende concrete tijden;
5. R14 — staffing/open need;
6. R15 — onbekende/ambigue taakcodes;
7. R16 — provenance;
8. R17 — integrale weekendketen;
9. R18 — volledige regressie/eindacceptatie.

Zie [`BASELINE-v0.4.md`](BASELINE-v0.4.md) voor het formele acceptatiecontract.

## Presentatierun

`run_v04_demo.py` is een post-acceptatie demonstratierunner voor projectpresentaties. Hij gebruikt de bestaande, geaccepteerde v0.4-productiecomponenten en maakt zichtbaar welke input DVK ontvangt, wat DVK afleidt, waarom een kandidaat wordt geprioriteerd, waar een mens beslist en welke output daarna ontstaat.

De presentatierun bevat vier deterministische scenario's:

1. **Goedkeuring end-to-end** — ShiftCatalog en brondata leiden tot open behoefte, kandidaatselectie, uitlegbare prioriteit, een DVK-voorstel, menselijke goedkeuring, `DutyAssignment` en een gewijzigde urenpositie.
2. **Afwijzing zonder assignment** — een mens wijst het DVK-voorstel af; er ontstaat geen assignment en de urenpositie verandert niet.
3. **Onbekende taakcode** — DVK signaleert de onbekende code expliciet en gokt of fuzzy-matcht niet.
4. **Afwijkende diensttijd** — het volledige concrete broninterval blijft behouden; DVK leidt alleen planbare segmenten af.

De demo is nadrukkelijk **geen vervanging van de formele pytest-suite**. De regressietests bewaken het acceptatiecontract; de demo maakt hetzelfde gedrag begrijpelijk en presenteerbaar voor projectleden.

Vanaf `code/Prototype/`:

```bash
python run_v04_demo.py
```

GitHub Actions voert de presentatierun naast de volledige regressiesuite uit, zodat zowel technische regressie als de reproduceerbare presentatie-uitvoer zichtbaar blijft.

## Belangrijkste structuur

```text
code/Prototype/
├── 22 cases.md
├── ontwerp-dvk-prototype-v0.2.md
├── ontwerp-dvk-prototype-v0.3.md
├── BASELINE-v0.3.md
├── BASELINE-v0.4.md
├── README.md
├── pyproject.toml
├── run_v04_demo.py
├── run_*.py
├── dvk/
│   ├── model.py
│   ├── workstream_model.py
│   ├── duty.py
│   ├── engine.py
│   ├── candidate_selection.py
│   ├── prioritization.py
│   ├── recommendation_planner.py
│   ├── proposals.py
│   ├── assignments.py
│   ├── real_data_import.py
│   ├── programma_adapter.py
│   ├── programma_client.py
│   ├── shift_catalog.py
│   ├── vrijwilligers_adapter.py
│   ├── vrijwilligers_client.py
│   ├── staffing.py
│   └── task_code_resolution.py
└── tests/
    ├── test_integrated_v03.py
    ├── test_integrated_v04.py
    └── ...
```

## Uitvoeren

Vanaf `code/Prototype/`:

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -e ".[test]"
pytest -q
python run_v04_demo.py
```

GitHub Actions voert de volledige regressiesuite, afzonderlijke acceptatiestappen en de presentatierun uit. Live Programma- en Vrijwilligersvalidatie wordt alleen in de daarvoor ingerichte handmatige workflowcontext uitgevoerd; gevoelige credentials worden niet in code, baseline of logs opgenomen.

## Scopegrens van v0.4

v0.4 valideert de read-only real-data-integratie en de volledige functionele keten. Buiten deze baseline vallen onder meer:

- automatisch schrijven naar Sportlink;
- productie-e-mail/notificaties;
- productie-authenticatie en -autorisatie;
- persistente workflow-/auditopslag;
- het vervangen van menselijke CKC-besluitvorming door automatische indeling.

## Baselineregel

Vanaf 13 september 2026 geldt:

> **Prototype v0.4 is functioneel geaccepteerd en vormt de actuele regressiebaseline voor de real-data-integratie van Ledendiensten. Nieuwe ontwikkeling moet R01–R18 én de onderliggende v0.3-baseline behouden, tenzij CKC expliciet een functionele wijziging besluit.**

## v0.5 — Teamnaamkoppeling Programma

De v0.5-ingang is `CkcProgrammaAdapter`, met teamlidmaatschappen uit de CKC Teams-export. De historische `SportlinkProgrammaAdapter` blijft de v0.4-interface. Gebruik voor kandidaatcontext de gecontroleerde `result.matches` en `result.team_memberships`, niet de interne auditweergave. Naamkoppeling, bronmeldingen, read-only lokale verificatie en acceptatiegrenzen staan in [DVK-v0.5-teamnaamkoppeling.md](DVK-v0.5-teamnaamkoppeling.md). De operationele aansluiting in PR #44 is beschreven bij de actuele kandidaatcontext; integrale v0.5-acceptatie blijft open.

## Lokale Sportlink CSV-exports

Kies **Ledendiensten & Vrijwilligersbeleid → Databronnen** om de exportmap in te stellen.
De voorgestelde map is `~/Development/DVK-Data/Sportlink-Exports/`.
DVK bewaart de gekozen map in `~/.config/dvk/settings.json`.
Plaats de handmatig geëxporteerde bestanden in de gekozen map.

| Sportlink-export | Exacte bestandsnaam |
| --- | --- |
| Leden | `Leden.csv` |
| Functies | `Functies.csv` |
| Commissies | `Commissies.csv` |
| Teams | `Teams.csv` |
| Overzicht per periode | `Overzicht per periode.csv` |
| Overzicht vorig seizoen (optioneel) | `Overzicht per periode vorig seizoen.csv` |

Gebruik bij handmatige import de kolommen uit **Algemeen verplicht** in de
[broncontracten](../../DVK-BRONCONTRACTEN-v0.5.md). Controleer vooral de adres-
en naamvelden en Afmelddatum bij Leden en de velden Teamsoort en Speeldag bij Teams.
De volgorde is vrij. Laat dubbele Leden-relatiecodes corrigeren door de ledenadministratie.

Vervang via Databronnen de vijf actuele bestanden samen en bevestig de vervanging.
De oorspronkelijke CSV-inhoud blijft behouden. Het optionele vorige seizoen blijft apart.
Kies daarna **Brongegevens vernieuwen** om de gegevens in te lezen. Het moment van
handmatig opslaan zegt niets over het werkelijke exportmoment.

De enige definitie voor standaardmap en bestandsnamen staat in
`dvk/sportlink_exports.py`; onderstaande ingangen gebruiken die definitie.

### Inventarisatie en toepassing

| Bestaande ingang | Gedrag na standaardisatie |
| --- | --- |
| `SportlinkRealDataAdapter.read_rows(path, dataset)` | Een expliciet pad blijft werken; `path=None` leest het bijbehorende standaardbestand. |
| `SportlinkRealDataAdapter.load_exports(...)` | Weggelaten paden lezen de vijf standaardbestanden. Elk expliciet pad of bestaande tekststream heeft voorrang. **Expliciet `duty_path=None` blijft de urenimport overslaan**, zoals in de bestaande taakplichtafleiding. |
| `run_programma_team_validation.py` | Zonder `--teams` wordt het standaard Teams-bestand gebruikt. `--teams` blijft een expliciet bestand van iedere locatie/naam accepteren; `--details` is ongewijzigd. |
| Streamlit Taakplichtcontrole | In PR #44: automatisch lezen bij functiegebruik; Brongegevens vernieuwen herleest de map. Bestanden en laadtijd zijn zichtbaar; geen vijf uploads meer. |
| Streamlit Databronnen / persoonskoppeling | In PR #44: Leden.csv wordt opnieuw uit dezelfde map gelezen bij expliciete synchronisatie. Persoonskoppeling en synchronisatiegevolgen blijven behouden. |
| Historische `SportlinkCsvImportAdapter.load_directory(...)` en `run_import_cases.py` | Ongewijzigd: v0.3 gebruikt geaccepteerde Engelstalige fixtures met **andere kolommen**, waaronder `members.csv`, `duty_hours.csv` en `teams.csv`. Dit zijn niet de vijf werkelijke Sportlink-exports. |
| Configuratie-CSV's | Het externe functieclassificatiebestand is de enige operationele classificatiebron. Het meegeleverde sjabloon dient voor eerste beschikbaarstelling. BL-14-dienstencatalogus: twee lokaal onderhouden bestanden; meegeleverde bestanden zijn uitsluitend uitgangsvoorbeelden, geen runtime-terugval. |
| Tests en voorbeelden | Historische geaccepteerde namen/fixtures blijven intact. Nieuwe padtests gebruiken uitsluitend synthetische exports in tijdelijke mappen. |

Er waren geen vaste Downloads-paden of andere hardgecodeerde persoonlijke
exportlocaties in de onderzochte repository. De bestaande presenter verwerkt tekststreams in geheugen; in PR #44 levert de gedeelde lokale bronservice die streams. Expliciete Python-paden/streams blijven ondersteund. Periode/seizoen blijft de bestaande expliciete invoer.

### Lokale controle en foutmeldingen

Gebruik vanaf `code/Prototype`, met de bestaande Pythonomgeving en reeds ingestelde
`SPORTLINK_CLIENT_ID`, hetzelfde read-only controlescript:

```bash
python run_programma_team_validation.py
python run_programma_team_validation.py --details
```

Een bestaand expliciet pad blijft toegestaan, bijvoorbeeld:

```bash
python run_programma_team_validation.py --teams "/lokaal/pad/eigen-export.csv" --details
```

De Python-import kan de standaardmap eveneens gebruiken:

```python
from dvk.real_data_import import SportlinkRealDataAdapter

source = SportlinkRealDataAdapter().load_exports()
# Of behoud expliciete argumenten/tekststreams; alleen weggelaten paden vallen terug.
# source = SportlinkRealDataAdapter().load_exports(teams_path="/lokaal/andere-naam.csv")
# source = SportlinkRealDataAdapter().load_exports(duty_path=None)  # bewust geen urenbron
```

Ontbrekende bestanden geven de ontbrekende naam, de verwachte locatie en de
opdracht de betreffende Sportlink-export daar te plaatsen. Onleesbare bestanden
geven een expliciete leesfout. Er worden geen mappen of lege vervangbestanden
aangemaakt en er wordt niet stilzwijgend met lege gegevens doorgegaan. Het
controlescript eindigt bij een bestandsfout met code 1 en doet dan geen API-aanroep;
de bestaande configuratiecontrole blijft gelden. Andere CLI-opties en exitcodes
zijn ongewijzigd.

Voor lokale acceptatie: plaats de vijf bestanden in de Finder-map, voer de
bovenstaande controle zonder `--teams` uit en vergelijk die met een run met een
expliciet Teams-pad. Controleer team 2, Rijnmond Cup, datum/tijd en bronmeldingen
zoals bij de geaccepteerde PR #41. Controleer in Streamlit dat de lokale bronnen bij functiegebruik worden ingelezen
en dat Brongegevens vernieuwen ze opnieuw leest. Gebruik voor een ontbrekend-bestandproef uitsluitend een synthetisch
of niet-bestaand expliciet pad; verwijder geen echte exports.

De standaardmap ligt buiten de repository. Gerichte Git-ignorepatronen beschermen
ook lokale kopieën met de standaardnamen, gedateerde/exportnamen en een map met
de standaardmapnaam binnen een checkout. Geaccepteerde fixtures en configuratie-CSV's
blijven zichtbaar en ongewijzigd. Plaats echte exports nooit in Git, tests of gedeelde logs.

Root README, backlog en productieroadmap bevatten geen lokale bestandsnamen die
moeten veranderen; er wordt geen productieopslag of nieuwe importworkflow vastgelegd.


## Operationele kandidaatcontext — ontwikkeling v0.5

De werkbranch `codex/actuele-kandidaatcontext` sluit de vijf lokale exports en de
Programma API aan op de bestaande kandidaten- en voorstelketen. De geregistreerde Sportlink-taakplicht is leidend voor de kandidatenbasis; de
DVK-afleiding dient de afzonderlijke Taakplichtcontrole. BL-03 sluit in Iteratie 2
de optionele historische CSV aan op prioriteit voor diensten in juli t/m december;
zie [broncontract en acceptatieprotocol](DVK-v0.5-iteratie2-historische-achterstand.md). Technisch geldige
Programma-lijsten, ook lege, worden vertrouwd volgens het CKC-besluit. Zie de
[werking, beperkingen en lokale acceptatiestappen](DVK-v0.5-actuele-kandidaatcontext.md).
De geaccepteerde v0.4-baseline en historische cases blijven ongewijzigd.


Zie voor de actuele PR #44-vervolgbediening, capaciteitsselectie, herleidbare
bronmeldingen en de daaropvolgende native tabel-/prestatieverbeteringen het
[vervolgacceptatieverslag](DVK-v0.5-vervolgacceptatie-ABC-DE.md).


Voor het praktijkvervolg vanaf `62da673` (stabiele scrollpositie bij dienstkeuze,
gemeten lookup-optimalisatie en optionele privacyveilige tijdmeting) zie het
[praktijkverslag en lokale heracceptatie](DVK-v0.5-vervolgacceptatie-ABC-DE.md#praktijkvervolg-selectie-scrollpositie-en-vertraging-25-oktober-2026).
Alleen de synthetische browserproef starten: `python -B tests/serve_synthetic_planning.py`.
Deze vervolgstap is technisch getest en wacht op lokale functionele heracceptatie.


## BL-14 — Lokale dienstencatalogus

Status: geïmplementeerd ter lokale functionele acceptatie; nog niet geaccepteerd.
De twee CSV-bestanden vervangen het rechtstreeks lezen van `Shift Catalog.xlsx`.
Er is geen catalogusbeheerscherm en geen Excel-parser nodig.

Plaats beide bestanden in de ingestelde exportmap. Gebruik UTF-8
(eventueel met BOM), **komma** als scheidingsteken en één kopregel. CSV met
puntkomma wordt niet automatisch geraden. Excel mag als editor worden gebruikt;
controleer bij opslaan dat de komma en UTF-8 behouden blijven. Komma's in waarden
vereisen normale CSV-aanhalingstekens. De meegeleverde `dvk/configuration/shift_*`
bestanden zijn een uitgangsvoorbeeld; DVK valt er nooit automatisch op terug.
Er worden geen bestanden in de lokale exportmap aangemaakt door DVK.

`shift_definitions.csv`:

```csv
task_code,service_type,duration_hours,minimum_staff,maximum_staff,friday_minimum,friday_maximum
EXAMPLE,Voorbeelddienst,2.5,1,3,,
```

Taakcodes zijn unieke niet-lege identifiers (letters, cijfers, `_` of `-`),
zonder spaties. Standaardduur is een positief eindig getal, geen eis aan de duur
van een concreet tijdvak. Bezetting vereist `0 <= minimum <= maximum`.
Vrijdagvelden zijn beide leeg of beide gevuld; zij gelden op de begindatum.

`shift_week_pattern.csv`:

```csv
weekday,starts_at,ends_at,task_code,date_from,date_to
4,18:00,20:30,EXAMPLE,,
4,23:00,02:00,EXAMPLE,2026-11-06,2026-11-06
```

Weekdag: maandag `0` tot zondag `6`. Lokale tijden: `HH:MM` (eventueel seconden),
zonder offset. Datums: `YYYY-MM-DD`. Beide datums leeg betekent wekelijks;
beide gevuld betekent aanvullend op die weekdag binnen de inclusieve periode.
Eén datum ontbreekt, omgekeerde perioden, onbekende taakcodes, gelijke tijden
en dubbele concrete momenten zijn fouten. Een eenmalige regel vereist de
juiste weekdag. Een vroegere eindtijd betekent de volgende kalenderdag.
De dienst hoort bij de begindatum, ook aan een periodegrens.
Ambigue/niet-bestaande lokale tijden worden bij het concretiseren voor de
gekozen periode geweigerd. Duur is werkelijk verstreken tijd, ook bij een
zomer-/wintertijdwisseling met geldige tijdgrenzen.

Alle taakcodes die ergens in een reguliere of incidentele regel worden gebruikt,
worden opgevraagd, ook buiten de geselecteerde datumperiode. Een definitie zonder
roosterregel wordt niet opgevraagd. Ten minste één roosterregel is vereist.

### Diensten en bezetting

Ledendienst Planning toont catalogusdiensten (ook volledig onbezet) plus ieder
feitelijk Sportlink-tijdvak met een opgevraagde bekende taakcode. Dienstidentiteit
is taakcode plus werkelijk begin/einde als UTC-instants; locatie is broncontext,
geen extra identiteit. Exacte overeenkomsten worden eenmaal getoond. Andere
begin-/eindtijden blijven afzonderlijk zichtbaar, ook bij volledige overlap.
Verschillende taakcodes blijven afzonderlijke dienstcontexten. Dat een lange
inroostering daardoor een extra dienst kan opleveren is bewust geaccepteerd.

Bezettingsprojectie behoudt de bargroep 701/741/761, positieve overlap op dezelfde
lokale begindatum en één telling per gekoppelde persoon per dienst. Niet-gekoppelde
bookings worden op booking-identiteit onderscheiden, nooit alleen op bronnaam.
Een broninroostering kan meerdere diensten bezetten; opgetelde dienstbezetting
is daarom geen aantal unieke Sportlink-inroosteringen. Bronbookings, hun IDs en
no-showreferenties worden niet gesplitst of herschreven.

Rooster Generator blijft gericht op vooraf bepaalde tijdvakken. Zijn bestaande
exacte/overlapadapterpaden zijn ongewijzigd; de aanvullende dienstinterpretatie
wordt uitsluitend in de Ledendienst Planning-keten geactiveerd.

### Dienstencatalogus (roosterindeling) opnieuw laden

De geladen catalogus hoort bij de duurzame planningssessie en blijft bij
navigatie of procesherstart behouden. Bewerken van de bestanden wijzigt die
sessie niet. Kies onder **Ledendienst Planning → 4. Diensten** de knop **Dienstencatalogus (roosterindeling) opnieuw laden**, direct boven **Feitelijke Sportlink-inroosteringen ophalen**. DVK leest/valideert beide bestanden, toont de waarschuwing en wacht op **Opnieuw laden bevestigen**.
Die bevestiging beëindigt de huidige sessie en tijdelijke indelingen en start
altijd een nieuwe sessie, ook bij ongewijzigde bestanden. Daarna is de
Sportlink-bezetting onbekend totdat handmatig succesvol opnieuw is opgehaald.
Annuleren of ongeldige configuratie behoudt de oude sessie. Duurzame no-shows,
intrekkingen en sanctiehistorie blijven behouden. Er is geen inhoudsvergelijking,
vingerafdruk of catalogusversiebeheer; alleen de actieve sessie bewaart haar
configuratie in de bestaande sessieopslag, zonder schemawijziging of migratie.
Een oude gevalideerde sessie zonder catalogus vraagt voor planning om een
bevestigde reload; bestaande werkgegevens worden niet automatisch verwijderd.
No-showbediening op de bewaarde broncontext blijft beschikbaar.


### Iteratie 8 — schermindeling en bronactualiteit (3 november 2026)

CKC heeft Iteratie 8 lokaal functioneel geaccepteerd op codecommit `69255327dcf5fc35a578bc12ace985afa0ffe900` in [draft-PR #65](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/65), nog niet gemerged. De vijf standaard ingeklapte secties zijn: 1 Instellingen, 2 Databronnen, 3 Wedstrijden, 4 Diensten en 5 Kandidaten. De gewone Planner toont geen demonstratie-/bronkeuzeradio; synthetische tests blijven beschikbaar. Onder **Databronnen → Bronstatus en actualiteit** staan acht bronnen met één tijdkolom **Laatst ingelezen door DVK**. CSV-tijden zijn lokale DVK-inleesmomenten; API-tijden zijn het begin van de DVK-ophaalactie, niet de actualisatietijd van Sportlink. Ontbrekende tijden heten **Onbekend**. `Overzicht per periode vorig seizoen.csv` toont type **CSV**, maar blijft functioneel optioneel. De catalogusbediening staat onder Diensten zoals hierboven beschreven; annuleren en bevestigen zijn lokaal getest. 1506 regressietests, 11 synthetische scripts en CI #422 geslaagd. Iteratie 9 (kandidaatselectie) is nog niet geïmplementeerd; Iteratie 10 blijft de integrale v0.5-acceptatie. Zie [acceptatieverslag](DVK-v0.5-iteratie8-acceptatie.md).

## A4.4.3b — Zelfstandige Sportlink-exportcomponent

`dvk.rpa_export.run_export_attempt(ExportAttempt(attempt_id, work_directory), progress=..., cancel_requested=...)`
voert één reeks uit via `dvk.rpa_sportlink`. De aanroeper levert een unieke technische ID zonder
persoonsgegevens en een nieuwe, lege, afgeschermde map per poging. Gebruik daarvoor nooit de
gepubliceerde exportmap. De component vereist lokaal geïnstalleerde Chrome en laadt de synchrone
Playwright-API pas bij browserstart. De beoogde proefversie is 1.66.1. Voor de praktijkproef kan
na toestemming een aparte ontwikkel-venv worden ingericht met de DVK-afhankelijkheden uit
`pyproject.toml` en `playwright==1.66.1`. Gebruik geen historische omgeving en installeer geen
aparte Chromium-distributie. De reguliere installatie volgt in A4.4.4.

De voortgangscallback ontvangt dictionaries met technische stap, poging-ID, dataset, volgnummer,
totaal en waar van toepassing geaggregeerde tellingen. De afbreekcallback retourneert een bool.
De component controleert dit verzoek tussen acties en tijdens wachtlussen. Een lopende synchrone
browseraanroep kan de reactie vertragen. Bewaking van een vastgelopen proces volgt in A4.4.4.

`RpaAttemptResult.to_dict()` levert een JSON-geschikte overdracht. Alleen `success` geeft vijf
relatieve paden onder `exports/`, het RPA-validatieresultaat, het bevestigde seizoen met beide
grenzen en het Amsterdamse voltooiingsmoment van de laatste download. Dit is een technisch
meetmoment. Sportlink garandeert daarmee geen generatietijd. Bij `failed` of `cancelled` blijft
de set onbeschikbaar. Bekijk `failed_step`, `error_code` en `cleanup_errors`. De component probeert
afmelding, context-, browser- en driverafsluiting en verwijdering van `browser-downloads/`
afzonderlijk. De aanroeper beheert de levensduur van de werkmap, inclusief eventuele restbestanden.
Bij latere integratie controleert DVK de hashes opnieuw vóór bevestigde publicatie. De component
publiceert zelf niets, schrijft geen publicatiemetadata en vernieuwt geen planning.

### Mac-proef A4.4.3c — uitsluitend na afzonderlijke toestemming

1. Controleer de geautoriseerde commit en stop bij een afwijking. Leg buiten de repository
   de toestand van de operationele exportmap met `destination_state()` onder `export_access()`
   en de toestand van de actieve planning vast voor vergelijking achteraf. Houd DVK tijdens de
   proef in rust. Gebruik alleen technische vergelijkingsresultaten in de rapportage.
2. Bereid per export bewust afwijkende persoonlijke kolomkeuzes voor. Schakel waar mogelijk
   gewenste velden uit en ongewenste velden in. Noteer alleen de aantallen afwijkingen per bron.
   Sluit de voorbereidingssessie. De component slaat persoonlijke voorkeuren niet op en herstelt
   ze niet. Wijzig tijdens de poging geen filters of kolommen.
3. Start vanuit `code/Prototype` in de geautoriseerde ontwikkel-venv onderstaande afzonderlijke
   proefaanroep. Geef de werkmap een lokale, afgeschermde bovenliggende map via `DVK_RPA_WORK`
   buiten de repository en de exportmap. Meld één keer interactief aan en laat het dashboard open.

```sh
python -B - <<'PY'
import os
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from dvk.export_contracts import rpa_columns
from dvk.export_set import validate_export_set
from dvk.rpa_export import ExportAttempt, run_export_attempt

with TemporaryDirectory(dir=os.environ["DVK_RPA_WORK"]) as tmp:
    root = Path(tmp)
    result = run_export_attempt(ExportAttempt(uuid4().hex, root),
                                progress=print, cancel_requested=lambda: False)
    print(result.outcome, result.failed_step, result.error_code, result.cleanup_errors)
    if result.outcome != "success":
        raise SystemExit(1)
    data = {k: (root / path).read_bytes() for k, path in result.files}
    assert validate_export_set(data, profile="rpa") == result.validation
    for key, raw in data.items():
        assert sha256(raw).hexdigest() == result.validation.sha256[key]
        print(key, len(rpa_columns(key)), result.validation.record_counts[key], "hash OK")
    print(result.exported_at, result.season)
assert not root.exists()
PY
```

4. Vergelijk per bron `columns_verified` met de voorbereide afwijkingen. `added` en `removed`
   tellen gecorrigeerde keuzes, `fixed_extra` telt aangevinkte niet-bedienbare extra opties.
   Controleer bij de proef of die werkelijk vast zijn. De eindcontrole vereist alle gewenste
   kolommen en geen selecteerbare extra's. Vergelijk `file_ready` met de schermtelling en de
   opnieuw gevalideerde CSV. Een bevestigde nul met geldige headers is toegestaan. Gebruik
   geen vaste A3-aantallen of doorlooptijden. Zonder aangetoonde afwijkende beginsituatie is
   onafhankelijkheid nog niet bewezen.
5. Controleer de zichtbare afmelding en sluiting, het verdwijnen van de tijdelijke map en het
   ongewijzigd blijven van de eerder vastgelegde bron- en planningstoestand. Bewaar geen CSV,
   schermafbeeldingen, traces, sessies, vrije browserfouten of persoonsgegevens in het verslag.

De kolomdialoog, labels, correctie van een afwijkend seizoen, nultelling en tijdelijke
Chrome-bestandsnaam zijn aannames tot deze proef. Bij afwijkingen gecontroleerd stoppen en
terugrapporteren. De proefaanroep ruimt ook de succesvolle tijdelijke set op.
