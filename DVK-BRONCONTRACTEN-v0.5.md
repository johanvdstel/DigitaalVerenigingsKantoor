# DVK v0.5 — Broncontracten voor zeven Sportlink-bronnen

## A4-broncontract voor de vijf exports (A4.4.2b)

Zie [integraal A4-ontwerp](docs/DVK-A4-ontwerp.md) voor de volledige definities en validatieregels. De tabel bepaalt de verplichte headers in deze implementatie. De oudere minimumdefinities verderop zijn historisch. De technische definitie staat in [export_contracts.py](code/Prototype/dvk/export_contracts.py). Een verplichte header kan een lege waarde bevatten. De bestaande waarderegels blijven gelden.

| Bron | Algemeen verplicht | Aanvullend voor RPA |
|---|---|---|
| Leden | Rel. code; Naam; Lidstatus; Status lidmaatschap; Geb.dat.; Afmelddatum; Postcode; Huisnummer; Toevoeging; Achternaam; Voorletter(s); Tussenvoegsel(s); Roepnaam | Lidsoort; Straatnaam; Plaats |
| Functies | Rel. code; Functie | Naam |
| Commissies | Rel. code; Commissie; Functie | Naam; Begindatum; Einddatum |
| Teams | Rel. code; Team; Teamrol; Spelend lid; Teamsoort; Speeldag | Naam |
| Overzicht per periode | Relatiecode; Verplichte punten; Gecorrigeerde punten; Voldaan; Nog ingedeeld; Niet ingedeeld | Volledige naam |

39 RPA-kolommen, 30 algemeen verplicht. Kolomvolgorde irrelevant, onbekende extra kolommen zonder invloed; originele bytes behouden. Geboortedatumaliases behouden. Dubbele Leden-relatiecodes (ook identiek) alle betrokken regels ongeldig, signaleren en betrokken personen uitsluiten, overige leden verwerken. Functies/Commissies/Teams mogen meerdere registraties per code hebben; optionele datumvelden behouden. V-03 is technisch verwerkt. Teamsoort en Speeldag zijn verplichte headers. BL-07 is reeds functioneel afgesloten, geen nieuwe verificatie van urenoverdracht. Overzicht: bestaande formule en persoonsgerichte foutafhandeling behouden; actueel seizoen controleren en metadata vastleggen. Blokkerende setfout verhindert publicatie, individuele administratieve fout niet automatisch. Zie ontwerp voor details.

### Publicatie en bronactualiteit

De profielen \`manual\` en \`rpa\` gebruiken dezelfde setvalidatie. Bij een bevestigde vervanging publiceert DVK de vijf ongewijzigde bestanden en \`.dvk-export-metadata.json\` in één herstelbare transactie. Een onafgeronde transactie blokkeert bronimport tot betrouwbaar herstel. Bestaande vijfbestandsregisters blijven herstelbaar.

Het bestand bevat versie, poging-ID, herkomst, export- en publicatiemoment, seizoen en grenzen, recordaantallen inclusief afgekeurde regels en SHA-256 per oorspronkelijk bestand. RPA vereist een bekend exportmoment en bevestigd actueel seizoen (1 juli t/m 30 juni, Europe/Amsterdam). Handmatige import laat onbewezen gegevens leeg. De controle gebruikt de fysieke bytes en recordaantallen binnen de beschermde leesactie. Ontbrekende of onbetrouwbare metadata laten de exportactualiteit onbekend. Een geldige CSV-set blijft dan bruikbaar.

## Geldende bronafspraken van Iteratie 11

- **O2** · onderscheid technisch lege respons, niet-operationele of niet-eenduidig gekoppelde wedstrijden, geen bruikbare wedstrijden en onbeschikbare/onbetrouwbare bronnen. Individuele afwijkingen maken niet de gehele planning onbruikbaar.
- **O3** · Programma-aanvraag ongewijzigd; alleen periode-relevante wedstrijdafwijkingen beïnvloeden planning, overige blijven in diagnostiek. Technische fouten, onbetrouwbare teamlidmaatschappen en onbetrouwbare datums niet zonder meer negeren.
- **O4** · uitsluitend catalogus bepaalt planbare diensten. Exacte koppeling op taakcode, datum, begin/einde. Afwijkende boekingen behouden, niet toevoegen of dubbel tellen; waarschuwing bij getroffen diensten, catalogus en maximum zichtbaar, Sportlink-bezetting en vrije capaciteit onbekend. Geen kandidaten of nieuwe indelingen daar; overige diensten bruikbaar. Buiten catalogus geraakte tijdelijke indelingen behouden en individueel corrigeerbaar. Correctie in Sportlink of Databronnen.
- **O5** · unieke officiële teamnaam direct; bij gelijknamige teams expliciete zaterdag/zondag in competitieomschrijving eerst. Beide dagen of geen unieke match bij expliciete dag: onopgelost, geen fallback. Alleen zonder expliciete dag werkelijke lokale wedstrijddag gebruiken. CKC 2 / Algemeen/Zaterdag en 2 / Algemeen/Zondag en Rijnmond Cup-normalisatie behouden. Competitieomschrijving bepaalt identiteit, niet feitelijke wedstrijdtijd. Geen gok; diagnostiek behouden. Vervangt afwijkende afspraak 10A.1.
- **O8** · externe function_classification.csv enige operationele classificatie. Template uitsluitend op verzoek bij ontbrekend bestand, nooit overschrijven. Zonder revisie en planning eerste geldige externe bestand automatisch activeren bij Planner of Taakplichtcontrole, zonder planning/API-aanroep. Ontbrekend/onleesbaar/ongeldig blokkeert nieuwe beoordeling/planning zonder bruikbare revisie; verwijzing Databronnen. Geaccepteerde revisie leidend tot expliciete activering; geen stille herlezing. Opgeslagen snapshot hervatbaar; oudere planning zonder revisie niet stil herclassificeren. Ingebouwde classificatie alleen historische regressies. Assistenttrainer Sen. persoonlijke en gezinsvrijstelling.

[Acceptatiebewijs Iteratie 11](code/Prototype/DVK-v0.5-iteratie-11-acceptatie.md).

### Exportselecties en laadgedrag

Selecteer de relevante velden volgens de A4-tabel bovenaan. Gebruik de relatiecode voor identiteit en de naam voor leesbaarheid. Teamsoort, Teamrol en Spelend lid moeten samen op dezelfde registratie staan voor B-02. De reguliere speeldag is van belang voor het onderscheiden van gelijknamige teams en voor het bestaande weekendbeleid. Voor Teams is een functieveld geen vervanging voor de afzonderlijke Functies- of Commissies-bron. Geb.dat. heeft voorrang als eerste gevulde ondersteunde geboortedatumkolom. Geb. dat. is mede toegestaan. Deze aanwijzingen sluiten aan op de [historische exportselectie-uitvraag](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/26). De veldtabellen bepalen de geldende vereisten.

Een expliciete nieuwe planning of bevestigde periodewisseling laadt beide API’s en lokale bronnen. Navigeren, gewone plannerhandelingen en hervatten lezen de vastgelegde broncontext terug. Kandidatenbronnen vernieuwen laadt Programma en de lokale bronnen. Vrijwilligers synchroniseren laadt feitelijke inroosteringen en de benodigde ledenbron. Exportvervanging vernieuwt een actieve planning niet automatisch. Bevestigde configuratievervanging beëindigt een bestaande planning; de gebruiker start zelf desgewenst een nieuwe planning.

De geaccepteerde Iteratie 11-bronafspraken staan hierboven. Historische reconstructies of open verificatiepunten hieronder krijgen door deze actualisatie geen nieuwe normatieve status.

---

**Historische documentatie / eerdere stand (geldt waar niet vervangen):**

**Status: concept ter functionele verificatie — NIET geaccepteerd.**  
**Opgesteld:** 9 oktober 2026, reconstructie uit code en geaccepteerde baseline op `prototype-v0.5`.  
**Doel:** overdraagbare registratie van de *minimumgegevens* die DVK per bron nodig heeft. Geen persoonsgegevens, bronregels, authenticatiegegevens of echte exports in deze repository.

## 1. Zeven bronnen en vaste aanleveringswijze

| Nr. | Bron | Aanlevering tot nader order | Adapter |
| --- | --- | --- | --- |
| 1 | Leden | Handmatig exportbestand, lokaal in DVK laden | `dvk/real_data_import.py` |
| 2 | Functies | Handmatig exportbestand, lokaal in DVK laden | `dvk/real_data_import.py` |
| 3 | Teams | Handmatig exportbestand, lokaal in DVK laden | `dvk/real_data_import.py` |
| 4 | Commissies | Handmatig exportbestand, lokaal in DVK laden | `dvk/real_data_import.py` |
| 5 | Overzicht per periode | Handmatig exportbestand, lokaal in DVK laden | `dvk/real_data_import.py` (`vrijwilligers_periode`) |
| 6 | Vrijwilligers | Read-only Sportlink Vrijwilligers API | `dvk/vrijwilligers_adapter.py` |
| 7 | Wedstrijden / Programma | Read-only Sportlink Programma API | `dvk/programma_adapter.py` |

**Niet veronderstellen** dat de vijf exports later automatisch door API's worden vervangen. API Vrijwilligers is iets anders dan de export Overzicht per periode. De CKC ShiftCatalog is een **aanvullende configuratiebron**, niet een achtste Sportlink-bron.

## 1a. Lokale bestandslocatie van de vijf exports

De standaardmap, exacte bestandsnamen en het gebruik van expliciete alternatieve
paden staan centraal beschreven in [Lokale Sportlink CSV-exports](code/Prototype/README.md#lokale-sportlink-csv-exports).
De exports worden handmatig vernieuwd; Streamlit behoudt de bestaande uploads en
leest geen lokale bestanden automatisch bij het starten. Deze locatieafspraak
wijzigt geen kolommen, encodering, scheidingstekens of inhoudelijk broncontract
en accepteert niet het overige reconstructieconcept.

## 2. Leeswijzer en status van de reconstructie

- **T — technisch verplicht:** importer weigert een CSV zonder deze kolom.
- **F — functioneel noodzakelijk:** geaccepteerd beleid of bestaande domeinlogica heeft dit veld nodig; ontbrekende waarde/kolom wordt soms alleen gesignaleerd. Dit is dus niet altijd een technisch afgedwongen minimum.
- **G — gebruikt, niet altijd vereist:** adapter verwerkt veld indien beschikbaar; exacte noodzaak voor alle situaties nog vaststellen.
- **V — verifiëren:** minimumstatus of feitelijke API-respons nog niet onafhankelijk bevestigd.

**Belangrijk:** deze reconstructie legt vast wat *aantoonbaar* in huidige code/baseline staat. Zij bewijst niet dat dit exact de volledige eerder mondeling vastgestelde minimumselectie is. Verschillen en lacunes moeten door opdrachtgever worden beoordeeld. Kolomverplichting, niet-lege waarde en semantische geldigheid zijn verschillende controles.

## 3. Bron 1 — Leden (export)

| Oorspronkelijke kolom | Status | Functie |
| --- | --- | --- |
| `Rel. code` | T | Stabiele persoonssleutel; koppeling met andere exports |
| `Naam` | T | Herkenbare presentatie, identiteitscontrole |
| `Lidstatus` | T/F | Actueel lidmaatschap, samen met afmelddatum |
| `Lidsoort` | T | Lidmaatschapscategorie |
| `Status lidmaatschap` | T | CKC-specifieke status, alleen expliciet gedefinieerde betekenissen |
| `Geb.dat.` | T (alternatief) / F | Geboortedatum, leeftijdsgrenzen en oudste-kindregel; technisch mag legacy `Geboortedatum` |
| `Afmelddatum` | F | Eerste dag waarop lidmaatschap niet meer geldig is; kan leeg zijn voor actuele leden |
| `Postcode` | F | Huishoudsleutel |
| `Huisnummer` | F | Huishoudsleutel |
| `Toevoeging` | F | Onderdeel van huishoudsleutel indien aanwezig; leeg is geldig |
| `Straatnaam` | F, nog niet T | Volledig adres, presentatie en diagnostiek; niet zelfstandig de huishoudsleutel |
| `Plaats` | F, nog niet T | Plaatsnaam, volledig adres en diagnostiek; niet zelfstandig de huishoudsleutel |
| `Naam ouder/verzorger 1`, `Naam ouder/verzorger 2`, `Contact via ouder/verzorger` | G | Broncontext/diagnostiek; **niet** gebruiken als huishoud- of gezinscriterium |
| `Spelactiviteiten (bond)` | G | Broncontext; **geen** vervanging voor Teams-bewijs |

**Controles:** niet-lege relatiecode; dubbele relatiecodes en conflicterende identiteit/status/adressen; geldige geboorte- en afmelddatums; peildatum; volledig adres voor huishoudconclusies. Niet alle functioneel noodzakelijke velden zijn al opgenomen in `REQUIRED_COLUMNS`. Bankgegevens horen niet in de DVK-minimumexport.

**Basis:** `real_data_import.py` `REQUIRED_COLUMNS`, ledenverwerking; herijkte baseline B-02/B-03/B-05/B-06.

## 4. Bron 2 — Functies (export)

| Oorspronkelijke kolom | Status | Functie |
| --- | --- | --- |
| `Rel. code` | T | Koppeling naar lid |
| `Naam` | F, nog niet T | Betekenisvolle leesbaarheid en herkenning van de functiehouder in DVK |
| `Functie` | T/F | Oorspronkelijke functietitel; CKC-classificatie betaald/onbetaald/erelid en vrijstelling |
| `Begindatum`, `Einddatum` | G, **niet aanwezig in gecontroleerde export** | Alleen verwerken als latere bronstructuur ze daadwerkelijk levert |

**Door opdrachtgever aangevuld minimum:** drie kolommen: `Rel. code`, `Naam`, `Functie`. De kolom `Naam` is vereist voor begrijpelijke weergave, ook al gebruikt de huidige importer vooral de relatiecode voor koppeling.\n\n**Controles:** bestaande relatiecode, originele functienaam bewaren, onbekende/lege functie signaleren, dubbelen niet dubbel tellen; exportmoment als geldigheidsgrens zolang begin/einddatum ontbreken. `Verzorger` blijft bronclassificatievraag BL-08. Gevoelige en bancaire exportkolommen zijn niet nodig.

**Basis:** `real_data_import.py`; herijkte baseline B-04/B-11 en broncontrole.

## 5. Bron 3 — Teams (export)

| Oorspronkelijke kolom | Status | Functie |
| --- | --- | --- |
| `Rel. code` | T | Koppeling naar lid |
| `Naam` | F, nog niet T | Herkenbare weergave van het teamlid |
| `Team` | T | Officiële teamnaam zonder clubvoorvoegsel |
| `Speeldag` | F bij team `2` | Bewaard als broncontext; zaterdag/zondag uitsluitend bij naam `2` |
| `Teamsoort` | **F, momenteel niet T** | Onderscheid `Bond` / `Vereniging` |
| `Teamrol` | T/F | Vereist `Teamspeler` voor kwalificerende deelname |
| `Spelend lid` | T/F | Vereist `Ja` voor kwalificerende deelname |
**Door opdrachtgever bevestigd minimum:** zes kolommen: `Rel. code`, `Naam`, `Team`, `Teamsoort`, `Teamrol`, `Spelend lid`. De aanwezigheid van `Naam` en `Teamsoort` is functioneel verplicht, hoewel de huidige importer ze nog niet beide als technische minimumkolommen afdwingt.\n\n**Controles:** alleen **dezelfde actuele teamregel** met `Teamsoort = Bond`, `Teamrol = Teamspeler`, `Spelend lid = Ja` bewijst bondsteamdeelname; meerdere regels zijn toegestaan. Onbekende/ontbrekende teamsoort of ongeldige speelstatus signaleren. **Open implementatieverschil:** importer accepteert technisch een bestand zonder `Teamsoort`, maar functioneel is deze kolom noodzakelijk. `Teamrol` en `Spelend lid` zijn door Sportlink gegenereerde waarden voor ingeschreven teamleden. Geen bancaire gegevens importeren.

**Basis:** `real_data_import.py`; `tests/test_real_data_import_v04.py`; baseline B-02.

## 6. Bron 4 — Commissies (export)

| Oorspronkelijke kolom | Status | Functie |
| --- | --- | --- |
| `Rel. code` | T | Koppeling naar lid |
| `Naam` | F, nog niet T | Herkenbare weergave van het commissielid |
| `Commissie` | T/F | Commissie-identiteit voor CKC-functieclassificatie |
| `Functie` | T/F | Oorspronkelijke functie binnen commissie |
| `Begindatum` | F, nog niet T | Start van de commissieregistratie; geaccepteerde export had dit voor alle registraties |
| `Einddatum` | G / in gecontroleerde export niet ingevuld | Alleen gebruiken indien werkelijk aangeleverd |

**Door opdrachtgever bevestigd minimum:** vijf kolommen: `Rel. code`, `Naam`, `Commissie`, `Functie`, `Begindatum`. `Einddatum` blijft buiten de minimumselectie. De huidige importer dwingt `Naam` en `Begindatum` nog niet als technische kolommen af.\n\n**Controles:** combinatie commissie + functie intact houden, bronrelatie controleren, datumvalidatie waar van toepassing, geen dubbeltelling met Functies, geen zelfbedachte einddatums. Vaststellen of `Begindatum` formeel als verplicht exportveld moet gelden (momenteel niet T).

**Basis:** `real_data_import.py`; herijkte baseline B-04/B-11.

## 7. Bron 5 — Overzicht per periode (export)

**Technische naam in code:** `vrijwilligers_periode`. Dit is **niet** de Vrijwilligers API.

| Oorspronkelijke kolom | Status | Betekenis |
| --- | --- | --- |
| `Relatiecode` | T | Koppeling naar lid; let op verschil met `Rel. code` |
| `Volledige naam` | F, nog niet T | Betekenisvolle leesbaarheid en herkenning van het lid in de urencontrole |
| `Verplichte punten` | T/F | Sportlink A — verplichte uren/punten |
| `Gecorrigeerde punten` | T/F | Sportlink B — correcties |
| `Voldaan` | T/F | Sportlink C — voldaan |
| `Nog ingedeeld` | T/F | Sportlink D — reeds ingedeeld |
| `Niet ingedeeld` | T/F | Sportlink E — resterend |

**Door opdrachtgever aangevuld minimum:** zeven kolommen: `Relatiecode`, `Volledige naam`, `Verplichte punten`, `Gecorrigeerde punten`, `Voldaan`, `Nog ingedeeld`, `Niet ingedeeld`. De huidige importer dwingt `Volledige naam` nog niet technisch af.\n\n**Controles:** vijf urenwaarden moeten aanwezig zijn en geldige gehele getallen zijn; controleer `E = A − B − C − D`; negatieve E kan geldig zijn; koppel op relatiecode; leg seizoen en ophaaldatum vast als importmetadata. Betekenis en praktische correctiecyclus B/C/D/E vragen aanvullende bronverificatie (BL-07). **Sportlink A is reeds met echte CKC-export functioneel getoetst.**

**Basis:** `real_data_import.py`, `hours_control.py`, herijkte baseline B-08/B-10.

### Afzonderlijke historische urenexport — BL-03

Historische bron: `~/Documents/DVK-Sportlink-exports/Overzicht per periode vorig seizoen.csv`, dezelfde CSV-kolomstructuur als de actuele urenexport. De planner levert het onmiddellijk voorafgaande seizoen; DVK leidt of verifieert dat bronseizoen niet zelfstandig. Koppeling uitsluitend op `Relatiecode`; `Niet ingedeeld` is de bronwaarde, getoetst aan A−B−C−D. Positieve achterstand telt als tweede criterium na actuele E voor diensten in **juli tot en met december** (`7 <= on_date.month <= 12`); januari t/m juni niet. Nul betekent geen achterstand; negatieve waarden blijven als bronfeit behouden en geven geen krediet. Actuele A/B/C/D/E blijven ongewijzigd.

Bij ontbrekend, onleesbaar of structureel ongeldig historisch bestand blijft planning bruikbaar met een zichtbare waarschuwing. Ontbrekende ledenregels, dubbele relatiecodes, ongeldige getallen en formuleverschillen leveren voor de betrokken kandidaat onbekende/onbetrouwbare historische achterstand op; geen uitsluiting of stilzwijgende nul. Voor rangschikking neutraal, in toelichting onderscheiden van bekende nul, ontbrekende bron en maanden buiten toepassing. Andere geldige historische records blijven bruikbaar. Taakplichtcontrole blijft onafhankelijk van deze optionele bron.

Dit specifieke broncontract is expliciet vastgesteld voor BL-03 en accepteert niet het overige reconstructieconcept. De technische parser hergebruikt de bestaande zes verplichte urenexportkolommen (relatiecode en A/B/C/D/E); extra kolommen worden getolereerd, naam wordt niet als sleutel gebruikt.

## 8. Bron 6 — Vrijwilligers (API)

**Endpoint:** `https://data.sportlink.com/vrijwilligers` (read-only).  
**Door bestaande client aangevraagde velden:** `naam,datumvanaf,datumtot,tijdvanaf,tijdtot,lokatie,heledag`.

| API-veld / parameter | Status | Functie |
| --- | --- | --- |
| `naam` | F in adapter | Vrijwilligersnaam; matching is niet automatisch unieke persoonsidentiteit |
| `datumvanaf` | F in adapter | Startdatum concrete registratie |
| `datumtot` | G/F | Einddatum concrete registratie |
| `tijdvanaf`, `tijdtot` | G/F | Tijdgrenzen; parsing/volledigheid bij acceptatie verifiëren |
| `lokatie` | G | Locatie van de dienst |
| `heledag` | G/V | Aangevraagd veld; exacte verwerking en noodzaak verifiëren |
| `vrijwilligerstaakcode` (requestparameter) | F | Taakcode voor bronopvraag en koppeling aan CKC-dienstencatalogus |
| `aantaldagen`, `weekoffset`, `client_id` (requestparameters) | G | Venster en authenticatie/configuratie; geen persoonsvelden |

**Door opdrachtgever bevestigd minimum:** zeven API-velden: `naam`, `datumvanaf`, `datumtot`, `tijdvanaf`, `tijdtot`, `lokatie`, `heledag`; daarnaast de aanvraagparameter `vrijwilligerstaakcode`. De exacte opbouw van `naam` en de betrouwbaarheid van koppeling met de Leden-export zijn nog te verifiëren bij API-acceptatie. De API levert geen relatienummer; ambigue persoonsmatches mogen niet automatisch worden toegewezen.\n\n**Controles:** taakcode, concrete dienstperiode, geldige tijdzone, unieke toewijzing aan dienst, feitelijke bezetting, niet-gokbare persoonsidentificatie, ontbrekende/ambigue registratie en bronactualiteit. De bestaande adapter leidt een technische boekingsidentiteit af; die is **niet hetzelfde** als een door Sportlink bevestigd stabiel boekings-ID. Live-respons en werkelijk minimumcontract zijn nog afzonderlijk te accepteren.

**Basis:** `vrijwilligers_adapter.py`, `vrijwilligers_client.py`, v0.4-baseline.

## 9. Bron 7 — Wedstrijden / Programma (API)

**Endpoint:** `https://data.sportlink.com/programma` (read-only).

**Door bestaande client aangevraagde velden (letterlijk):**

```text
wedstrijddatum,wedstrijdcode,wedstrijdnummer,teamnaam,
thuisteamclubrelatiecode,uitteamclubrelatiecode,thuisteamid,thuisteam,
uitteamid,uitteam,teamvolgorde,competitiesoort,competitie,klasse,poule,
aanvangstijd,status,accommodatie,veld,locatie,plaats
```

| Veld(en) | Status | Functie |
| --- | --- | --- |
| `wedstrijddatum` | F | Wedstrijddatum/-tijd; adapter valideert |
| `wedstrijdcode` of `wedstrijdnummer` | F/G | Wedstrijdidentificatie; adapter gebruikt fallback |
| `thuisteamclubrelatiecode`, `uitteamclubrelatiecode` | F | Bepalen of CKC thuis of uit speelt; precies één CKC-zijde |
| `thuisteamid`, `uitteamid` | G | Competitiegebonden bron-ID; geen gedeelde v0.5-teamidentiteit en geen afwijzing op `-1` |
| `thuisteam`, `uitteam` | F | Officiële naam van de via clubcode vastgestelde CKC-zijde |
| `status` | F | Operationeel vs afgelast/uitgesteld e.d. |
| `accommodatie` | G | Locatiecontext |
| `teamnaam`, `teamvolgorde`, `competitiesoort`, `competitie`, `klasse`, `poule`, `aanvangstijd`, `veld`, `locatie`, `plaats` | G/V | Wel aangevraagd; per veld vaststellen of noodzakelijk voor planning of uitsluitend context |

**Door opdrachtgever bevestigd uitgangspunt:** alle **21** door de bestaande adapter aangevraagde API-velden blijven in het broncontract. Tijdens API-acceptatie wordt per veld vastgesteld of het verplicht of optioneel is; de huidige tabel is nog geen definitieve validatiespecificatie.\n\n**Controles:** CKC-clubrelatiecode, HOME/AWAY, teamidentiteit, geldige wedstrijdtijd, unieke wedstrijd, niet-operationele status uitsluiten van normale kandidaatcontext, bronactualiteit en wedstrijdconflicten. Een aangevraagd API-veld is niet automatisch een functioneel verplicht veld; valideer met echte API-respons zonder persoonsgegevens te publiceren.

**Historische naamkoppeling (10A.1/10A.2, 26 november 2026; voor gelijknamige teams vervangen door O5):** `CkcProgrammaAdapter` koppelt unieke officiële teamnamen rechtstreeks; bij gelijknamige teams telt uitsluitend een eenduidige match tussen de werkelijke lokale wedstrijddag en de vaste `Speeldag` uit Teams.csv. Competitieomschrijving is géén koppelcriterium. Het onderscheid voor de twee teams `2` en de bestaande `Rijnmond Cup`/`Rijnmondcup`-normalisatie blijven bestaan. Niet-eenduidig koppelbare **operationele** wedstrijden worden zonder gok uit de kandidaatcontext gelaten, met `WARNING`, behouden brongegevens en een zichtbare telling onder Databronnen; overige wedstrijden blijven bruikbaar. Niet-operationele onopgeloste wedstrijden blijven `INFO`; onopgeloste teamlidmaatschappen en andere technische bronfouten blijven blokkerend. Geaccepteerde restrisico's: mogelijk verkeerde koppeling van verplaatste wedstrijden en het missen van conflicten/voorkeuren door overgeslagen wedstrijden. Zie [actueel teamkoppelcontract](code/Prototype/DVK-v0.5-teamnaamkoppeling.md) en [acceptatieverslag](code/Prototype/DVK-v0.5-iteratie-10a-acceptatie.md). Dit besluit accepteert niet het overige conceptcontract; v0.4-regressies blijven ongewijzigd.

**Basis:** `programma_adapter.py`, `programma_client.py`, `programma_team_adapter.py`, `team_linking.py`, v0.4-baseline en naamkoppelopdracht 24 oktober 2026.

### Operationeel besluit Programma — actuele kandidaatcontext (24 oktober 2026)

CKC vertrouwt technisch geslaagde Programma-aanvragen met een geldige lijst,
ook een lege lijst. DVK controleert geen volledigheid, periode-dekking,
aantallen of mogelijke afkapping. De planner blijft verantwoordelijk voor de
beoordeling in wedstrijdcontext. Technische fouten, lege HTTP-body's en
API-foutobjecten zijn geen bewijs voor nul wedstrijden: zij worden zichtbaar
gemeld en leveren geen kandidaatvoorstellen. Transportherhalingen volgen de
bestaande Rooster2-aanpak. Zie [uitwerking en lokale acceptatie](code/Prototype/DVK-v0.5-actuele-kandidaatcontext.md).
Dit besluit accepteert niet het overige conceptcontract of de volledige v0.5.

## 10. Overkoepelende import- en bronregels

1. **Relatiesleutel:** `Rel. code` in vier exports, `Relatiecode` in Overzicht per periode; niet koppelen op alleen naam. API Vrijwilligers vereist aparte verificatie van betrouwbare persoonsmatching.
2. **Peildatum:** importtijd, aangeleverde bron-ophaaldatum en relevant seizoen/venster onderscheiden. Een oudere bron dan vorige planning of niet-vernieuwde bron signaleren.
3. **CSV-validatie:** exact herkende kolomnamen, expliciete fout bij ontbrekende technische minimumkolommen, extra onbekende kolommen tolereren, geen stille default voor ontbrekende noodzakelijke feiten.
4. **Bronwaarheid:** Sportlink blijft bronhouder. `SOURCE_FACT`, `CONFIGURATION` en `DERIVED` niet vermengen.
5. **Privacy:** alleen noodzakelijke velden importeren; geen bankgegevens, ruwe CKC-exports, persoonsrecords of API-credentials in GitHub/Codex/ChatGPT.
6. **Toekomstige productie:** veilige, beheerde upload/importfunctionaliteit voor vijf exports; twee read-only API-integraties. Productie-inrichting is een latere fase.

## 11. Open verificatiepunten vóór formele acceptatie

- **V-01:** Zijn dit werkelijk alle *eerder afgesproken* minimumvelden per bron, of bestaan nog aanvullende historische veldlijsten in oudere chats/documentatie?
- **V-02:** Leden: formeel verplicht stellen van `Afmelddatum`, `Postcode`, `Huisnummer` en eventuele andere functionele bronkolommen, met onderscheid tussen aanwezige kolom en lege toegestane waarde.
- **V-03:** Teams: `Teamsoort` van gesignaleerd ontbrekend naar technisch verplicht brengen? Dit vraagt apart code- en testbesluit, geen wijziging door dit document.
- **V-04:** Commissies: opdrachtgever bevestigde `Begindatum` en `Naam` als verplichte exportkolommen; technische importvalidatie volgt afzonderlijk.
- **V-05:** Vrijwilligers API: welke velden en stabiele identificatie levert de echte respons; hoe zijn naam en relatiecode betrouwbaar te koppelen?
- **V-06:** Programma API: welke aangevraagde velden zijn werkelijk noodzakelijk en betrouwbaar aanwezig; klopt teamkoppeling met Teams-export?
- **V-07:** Overzicht per periode: bevestig B/C/D/E en seizoenssemantiek bij planner; houd BL-03 vorigeseizoensachterstand apart van A.
- **V-08:** Controleer bestaande historische broncontractdocumenten en oorspronkelijke afspraken vóór het label *definitief minimum* wordt toegekend.

## 12. Acceptatie en change control

Dit document is een **reconstructieconcept**, geen stilzwijgende nieuwe functionele baseline. De opdrachtgever beoordeelt de veldlijsten en open punten. Pas na expliciet akkoord en zo nodig correcties mergen naar `prototype-v0.5`. Technische strengere importvalidatie volgt later in afzonderlijke, geteste ontwikkelstappen; **geen codewijzigingen in deze documentatie-PR**.

**Referenties:** `code/Prototype/dvk/real_data_import.py`, `dvk/vrijwilligers_adapter.py`, `dvk/programma_adapter.py`, `tests/test_real_data_import_v04.py`, `DVK-v0.5-herijkte-functionele-baseline-Ledendiensten.md`, `BASELINE-v0.4.md`, `BACKLOG.md`.


## BL-14 — Goedgekeurde aanvulling Iteratie 4

Deze specifieke aanvulling volgt de CKC-goedgekeurde BL-14-implementatieopdracht;
zij accepteert niet de overige open punten van dit reconstructieconcept.
De catalogus bestaat uit twee lokale CKC-configuratiebestanden:
`shift_definitions.csv` en `shift_week_pattern.csv` onder
`~/Documents/DVK-Sportlink-exports/`, in plaats van rechtstreeks
`Shift Catalog.xlsx`. Zie [volledig CSV- en sessiecontract](code/Prototype/README.md#bl-14--lokale-dienstencatalogus).

Alle gebruikte rooster-taakcodes worden periode-onafhankelijk uitgevraagd;
ongebruikte definities niet. De catalogus biedt ook volledig onbezet gebleven
momenten. Sportlink biedt feitelijke inroosteringen. Ledendienst Planning
accepteert ieder geldig broninterval met een opgevraagde bekende taakcode,
ook zonder rooster-overlap. Identiteit is taakcode plus UTC-begin/einde;
exacte overeenkomsten worden eenmaal getoond, afwijkende of overlappende
intervallen blijven aparte momenten. Locatie blijft broncontext. Bezettingsnormen
volgen de taakcode en begindatum; duur volgt de concrete tijden.
De bestaande bargroep en bezettingsprojectie, booking-ID's, provenance,
persoonskoppeling en atomaire bronpublicatie blijven behouden.

`Reload catalog` vervangt na validatie en expliciete bevestiging altijd de
sessie, zonder inhoudsvergelijking. Oude bronbezetting is daarna niet geldig;
een nieuwe geslaagde API-uitvraag is nodig. Ongeldige configuratie/annuleren
behoudt de oude sessie. Duurzame no-showfeiten blijven zelfstandig bewaard.
Rooster Generator behoudt zijn bestaande tijdvakinterpretatie.
Implementatie is nog niet functioneel geaccepteerd; zie [Iteratie 4](code/Prototype/DVK-v0.5-iteratie4-BL14.md).
