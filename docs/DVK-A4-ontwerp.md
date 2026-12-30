# DVK A4 — Integratie RPA-bronvernieuwing

Status 30 december 2026: A4.0–A4.4 afgesloten; A4.5 en A4.5-add functioneel geaccepteerd. Geldend herontwerp staat in de laatste sectie; eerdere ontwerpbesluiten zijn historisch waar vervangen. PR #83 draft; merge en formele A4-afsluiting volgen.

## A4.0 — A3 referentie
A1 inventarisatie, A2 compatibiliteit en A3 Playwright-proef afgerond. A3 geaccepteerd 24 december 2026. Koude start: Python 3.13.15, Playwright 1.66.1, Greenlet 3.5.6, Chrome 159.0.8154.58; één interactieve login, vijf exports (663/136/145/463/663 records), 73,4 seconden, seizoen 2026/2027, logout en sluiting. Dit zijn waarnemingen, geen vaste acceptatienormen. A3 stelde zoekfilters in maar niet expliciet alle exportkolommen; onafhankelijkheid van gebruikersinstellingen is nog onbewezen.
Lokale proefomgeving: ~/Documents/Codex/2026-12-23/new-chat/work/DVK-RPA-A3. Definitief: proefcode/a3.py, reeks.py, leden_auto.py; historisch: leden.py, select.tmp. Start vanuit proefmap: .venv/bin/python -IB proefcode/a3.py. Log technische-resultaten/a3.txt (overschrijfbaar); eerdere logs a3-eerste-run-14b78cf2.txt en a32b.txt. Laatste exports ~/Downloads/DVK-A3-20261224-122639-8679fc36. Proefcode niet in Git; hashes pas bij inventarisatie vastgesteld; eindrapport in Codex-chat. Afhankelijk van naastgelegen w2/code/Prototype (e49bddd83c6e25f842956530e598bf64b9f60da5; volgens inventarisatie alleen documentaire verschillen met main). Geen nieuwe proef uitgevoerd.

## A4.1 — Functioneel ontwerp
| ID | Besluit |
|---|---|
| F1 | RPA onder Ledendiensten → Databronnen. |
| F2 | Alleen expliciet starten; niet bij opstarten, nieuwe planning of periodewissel. |
| F3 | Ophalen, publiceren en laden gescheiden; actieve planning niet impliciet wijzigen. |
| F6 | Actualiteit van integrale set tonen. |
| F8 | Eén interactieve Sportlink-login per poging. |
| F9 | Zichtbare voortgang en afbreekmogelijkheid. |
| F12 | Altijd alle vijf exports. |
| F13 | Validatie conform A3 en bestaande DVK-validatie, uitgewerkt in A4.2. |
| F14 | Integrale publicatie na één expliciete bevestiging. |
| F15 | Actualiteit pas na geslaagde publicatie wijzigen. |
| F16 | Mislukte export of blokkerende validatie verwerpt hele nieuwe set. |
| F17 | Geen automatische retry of gedeeltelijke hervatting. |
| F18 | Tijdelijke resultaten opruimen en RPA-browser beëindigen bij afbreken/verwerpen. |
| F19 | Voortgang behouden bij fout; stap, bekende oorzaak, herstel/opruimresultaat en vervolgactie tonen. |
| F20 | Bestaand publicatieherstel hergebruiken; bij mislukt herstel import blokkeren. |
| F21 | Handmatige import blijft alternatief. |

F4, F5, F7, F10, F11 ingetrokken; geen selectieve export of gemengde set. Geen planningwijziging, Sportlink-writeback, automatische planning van exports of historische RPA.

## A4.2.1–2 — Broncontracten
RPA selecteert exact de hieronder genoemde 39 kolommen; algemene DVK-import vereist 30 daarvan. Kolomvolgorde irrelevant, onbekende extra kolommen mogen geen invloed hebben. Originele CSV-bytes behouden. Verplichte header betekent niet dat iedere waarde gevuld moet zijn.

| Export | Algemeen verplicht | Aanvullend verplicht voor RPA |
|---|---|---|
| Leden | Rel. code; Naam; Lidstatus; Status lidmaatschap; Geb.dat.; Afmelddatum; Postcode; Huisnummer; Toevoeging; Achternaam; Voorletter(s); Tussenvoegsel(s); Roepnaam | Lidsoort; Straatnaam; Plaats |
| Functies | Rel. code; Functie | Naam |
| Commissies | Rel. code; Commissie; Functie | Naam; Begindatum; Einddatum |
| Teams | Rel. code; Team; Teamrol; Spelend lid; Teamsoort; Speeldag | Naam |
| Overzicht per periode | Relatiecode; Verplichte punten; Gecorrigeerde punten; Voldaan; Nog ingedeeld; Niet ingedeeld | Volledige naam |

Leden: bestaande geboortedatumaliases behouden. Lidsoort wordt algemeen optioneel. Geen oudervelden of Spelactiviteiten (bond) selecteren. Huishoudsleutel Postcode/Huisnummer/Toevoeging; naamdelen voor API-koppeling, geen gok of fallback, Tussenvoegsel(s) mag leeg zijn. Iedere dubbele relatiecode is ongeldig, ook identieke regels: alle betrokken regels signaleren voor ledenadministratie, betrokken personen uitsluiten van taakstelling, overige leden verwerken. Geen vergelijking van extra kolommen. Recreatief als directe persoonlijke vrijstelling is onjuist maar blijft buiten A4; backlog. Erelidstatus blijft bronfeit. Bestaande lidmaatschapsdatumlogica niet heropenen.
Functies: meerdere registraties legitiem, ook identieke regels behouden zonder dubbele rechten. Optionele begin/einddatum indien geleverd blijven ondersteund; Sportlink biedt deze hier niet aan. Geen synthetische datums. Bestaande classificatie en defensieve signalen behouden.
Commissies: beschikbare begin/einddatum meenemen wegens downstream datumlogica (inclusieve grenzen); algemeen optioneel, leeg toegestaan. Meervoudige registraties en classificatie behouden.
Teams: Teamsoort en Speeldag algemeen verplicht (V-03). B-02 vereist Bond, Teamspeler en Spelend lid Ja op dezelfde rij. Bestaande speeldag-, teamidentiteit-, weekend- en conflictregels behouden; geen uniciteit op relatiecode.
Overzicht: A/B/C/D/E zijn eindige gehele getallen, E=A−B−C−D; bron-E en berekende E behouden, afwijking signaleert en sluit persoon uit. Sportlink A leidend; positieve A en E voor kandidaat. Negatieve B/E toegestaan; geen nieuwe beleidsregels voor andere negatieve waarden. Ongeldige waarden, dubbele posities (ook identiek), onbekende/lege codes persoonsgericht behandelen, niet gokken. Eén betrouwbare positie per code/seizoen. BL-07 blijft gesloten. Actueel seizoen controleren en vastleggen; geen extra selectie tenzij aantoonbaar nodig (herzien P-B06).
T01–T04 expliciete selectie en onafhankelijkheid realiseren; T05 dubbele Leden-codes corrigeren; T06 structureel versus inhoudelijk contract volgens bovenstaande tabel; T07–T08 regressies voor extra/ontbrekende/herordende kolommen; T09 verschil strikte en gewone CSV-parser naar backlog; T10 integrale bestandsherkenning behouden tenzij tests probleem aantonen. Persoonsfouten onderscheiden van blokkerende setfouten. Bestaande inhoudelijke validatie hergebruiken, geen tweede formule.

## A4.2.3 — RPA-inrichting
R-B01–06: oorspronkelijke A3 intact; definitieve code en acceptatiebewijs duurzaam in Git; geen persoonsgegevens, sessies, credentials, CSV's, .venv of profielen; historische referentie gescheiden van operationele code en installatiepakket; bewezen code hergebruiken zonder lokale W2-afhankelijkheid. Leg versies, startcommando, hashes en privacygecontroleerd bewijs vast. Dit veiligstellen volgt bij uitvoering, niet bij deze documentaire PR.
K-B01–07: hergebruik navigatie/zoek/download; centrale machineleesbare kolomdefinities; gewenste selecteren en ongewenste deselecteren; CSV-header na download controleren (vooraf alleen indien technisch nodig); stoppen als selectie niet betrouwbaar realiseerbaar; geen gebruikersconfiguratie; onafhankelijkheid praktisch aantonen. Geen oorspronkelijke Sportlink-instellingen opslaan/herstellen. 
S-B01–04: A3-seizoencontrole hergebruiken (Amsterdam, juli–juni, periode en grenzen); geen extra selectie tenzij nodig; bevestigd seizoen en werkelijk exportmoment vastleggen; alleen actueel seizoen.
P-R01–08: sequentieel; RPA verkrijgt, DVK valideert/publiceert; vijf tijdelijke bestanden samen; één actieve poging; voortgang/afbreken; geen automatische herstart/parallel/hervatten; publicatie en laden gescheiden; DVK geeft tijdelijke werkmap als parameter, RPA geen eigen locatieconfiguratie. Zes gebruikersstatussen: Gereed, Aanmelden, Bezig, Wacht op bevestiging, Publiceren, Beëindigd (resultaat gepubliceerd/verworpen/afgebroken/mislukt). Interne statussen naar technische behoefte.

## A4.2.4 — Applicatiearchitectuur
I-B01–07: afzonderlijk Python-proces in dezelfde installatie en omgeving; compacte procesbeheerservice buiten Streamlit, synchrone A3-code hergebruiken; lokale statusbestanden en periodieke fragmentverversing; onafhankelijk van scherm/sessie; één onafgehandelde poging inclusief bevestiging met procesoverschrijdende lock; gecontroleerd en zo nodig gericht geforceerd beëindigen, verlies hoofdproces bewaken, persoonlijke browsers ongemoeid; geen aanvullende infrastructuur.
Navigeren, pagina vernieuwen of DVK-browser sluiten laat RPA doorlopen zolang server actief is; stoppen DVK beëindigt RPA; sluiten RPA-Chrome breekt poging af. Illustratieve communicatie status.json, result.json, cancel.request.
B-I01–06: lokale DVK-datamap als basis tijdelijke werkruimte (bijv. RPA-Work/poging-ID/downloads); unieke map en opruimen; gemeenschappelijke validatie/publicatie (export_set.py: possible_assignments, export_signal_counts, destination_state, publish_export_set, recover_export_set); metadata apart van CSV; metadata integraal publiceren/herstellen; alleen bekende actualiteit tonen. Metadata: poging-ID, herkomst, werkelijk exportmoment, publicatiemoment, seizoen en grenzen, recordaantallen. Handmatige importdatum niet als exportdatum presenteren. Bestaande configureerbare Sportlink-Exports bestemming behouden. UI Databronnen toont actuele set, voortgang, afbreken, resultaat en expliciete publicatie/verwerpen; handmatige route behouden. Brongegevens vernieuwen afzonderlijk.

## A4.2.5 — Runtime
RT-B01–07: reguliere DVK-venv; Playwright 1.66.1 uitgangspunt, indirecte afhankelijkheden via bestaande definities; Chrome lokaal geïnstalleerd; zichtbaar tijdelijk geïsoleerd profiel; reguliere installatie uitbreiden; ontbrekende componenten begrijpelijk melden, handmatige route behouden; macOS Intel/Apple Silicon en Windows gebruikersplatformen, Ubuntu bestaande CI. Geen andere browserondersteuning of onnodige upgrades.

## A4.2.6 — Fouten, beveiliging en logging
FB-B01–08: bestaande set en planning beschermen; bestaande foutafhandeling/herstel hergebruiken; gecontroleerd stoppen en gericht escaleren; volledige procesketen op macOS/Windows aantoonbaar beëindigen; geen credentials/sessies/onnodige persoonsgegevens bewaren; tijdelijke bestanden lokaal afschermen en opruimen; afzonderlijk technisch log zonder persoonsgegevens; laatste tien afgehandelde pogingen bewaren.
Bij ontbrekende runtime, login-, netwerk-, schermstructuur-, selectie-, download- of blokkerende validatiefout stoppen zonder publicatie. Persoonsfouten persoonsgericht. Publicatiefout herstellen; mislukt herstel blokkeert import. Bij vastlopen of verlies hoofdproces eigen procesketen beëindigen. Geen lock vrijgeven zolang beëindiging niet bevestigd; nieuwe poging blokkeren en melden. POSIX-procesgroepen en Windows Job Objects zijn kandidaten, geen verplicht implementatiemiddel. Geen persoonlijke Chrome-sessies raken. Geen standaard screenshots/traces, cookies, CSV-inhoud, namen of relatiecodes in logs; exceptiontekst controleren. Log tijd, poging-ID, stap, aantallen, foutcode en herstelresultaat. Achtergebleven bestanden veilig opruimen.

## A4.2.7 — Tests
TS-B01–08: vier niveaus (technisch, integratie/regressie, macOS-praktijk, Windows-verificatie); synthetische data en geen echte login in CI; alle A4-bronwijzigingen testen; bestaande regressies en CI behouden; echte Sportlink op macOS; geen vaste A3-aantallen/tijden; Windows na A4 vóór W3; bewijs in acceptatieverslag.
Technisch: proces, exclusiviteit, communicatie, selectie, headers, extra/volgorde, seizoen, tijdelijke bestanden, metadata, fouten, privacy. Integratie: vijf broncontracten, handmatige import, taakplicht/classificatie, planning starten/hervatten, beide API's, dashboard/kandidaten, no-show, publicatie/herstel. Tests alleen wijzigen bij expliciet gewijzigde verwachting.
Praktijk: koude start reguliere installatie; één login; vijf juiste exports; afwijkende voorafgaande selecties; seizoen/inhoud/aantallen; voortgang/navigatie/exclusiviteit; publiceren én verwerpen; afbreken/fouten/onverwachte beëindiging; metadata/log/opruiming; bestaande functionaliteit. Persoonlijke Chrome-sessies beschermen. Reactietijd afbreken nog vast te stellen. Windows-procesbeheersing en runtimecompatibiliteit nog onbewezen.

## A4.2.8 — Afsluiting en vervolg
Ontwerp integraal geaccepteerd. Geen implementatie of nieuwe tests tijdens ontwerp. Open verificaties: echte kolomselectie, onafhankelijkheid, procesbeëindiging, metadataherstel, reguliere installatie, Windows. Eerst documentaire acceptatie, dan A4.3 planning, expliciete Codex-opdracht A4.4, A4.5 macOS-acceptatie en afzonderlijke merge-toestemming. Daarna praktische Windows-verificatie en W3. BL-13-writeback buiten scope. Geen nieuwe database, server, taakplanner of beleidsherontwerp.

## A4.3 — Geaccepteerde implementatieplanning

Geaccepteerd op 27 december 2026. ChatGPT voert regie en documentaire vastlegging; Codex voert technische opdrachten uit; opdrachtgever accepteert en autoriseert merges afzonderlijk. Per afgebakende opdracht eerst read-only inventarisatie, daarna expliciete uitvoeringsgoedkeuring conform AGENTS.md.

| Besluit | Afspraak |
|---|---|
| IP-B01 | Vijf uitvoeringswerkpakketten A4.4.1–5. |
| IP-B02 | A3 eerst duurzaam veiligstellen in afzonderlijke historische directory en afzonderlijke PR, vóór operationeel hergebruik. |
| IP-B03 | Eerst broncontracten en publicatie, daarna operationele RPA-component, daarna DVK-integratie. |
| IP-B04 | Eén operationele draft-PR voor A4.4.2–5 en acceptatiedocumentatie, vanaf bijgewerkte main. |
| IP-B05 | Drie macOS-acceptatieronden, documentaire afronding en afzonderlijke merge-toestemming. |

| Werkpakket | Scope en verificatie |
|---|---|
| A4.4.1 | A3 read-only inventariseren, privacyveilig archiveren, accepteren en afzonderlijk mergen (archive/dvk-a3-reference). |
| A4.4.2 | Broncontracten, persoonsgerichte fouten, gemeenschappelijke validatie/publicatie en metadata/herstel; bestaande handmatige route behouden. |
| A4.4.3 | Operationele RPA-component zonder lokale W2-afhankelijkheid; vroege praktijkproef met bewust afwijkende voorafgaande kolomselecties. |
| A4.4.4 | Procesbeheersing, Databronnen-UI, runtime en reguliere installatie; uitsluiting historische code uit macOS- en Windows-distributiepakketten verifiëren. |
| A4.4.5 | Integrale technische verificatie, volledige regressies en bestaande Ubuntu- en Windows-CI. |

Operationele werkbranch: codex/dvk-a4-rpa-integration, vanaf main na merge van de historische PR. A4.5: normale uitvoering, veiligheid en uitzonderingen, functionele regressie op macOS; daarna acceptatieverslag (docs/DVK-A4-acceptatieverslag.md), documentaire afronding en afzonderlijke merge-toestemming. Praktische Windows-verificatie na A4 en vóór W3. Geen vaste A3-aantallen of doorlooptijden als acceptatienorm.

## A4.4.1 — Historische veiligstelling

A4.4.1a en A4.4.1b formeel geaccepteerd op 27 december 2026. Technische oplevercommit 837e98be4830d6c3e30f1c6940464916b7dbfaec, PR #82, baseline 501c6d157144868109d4cd7257f550478d7ca5b4. De [historische referentie](historisch/DVK-RPA-A3/README.md) en [acceptatiebewijs](historisch/DVK-RPA-A3/ACCEPTATIE.md) vervangen de eerdere status dat de proefcode nog niet in Git stond; oorspronkelijke A4.0-waarnemingen blijven historisch.

| Besluit | Geaccepteerde uitvoering |
|---|---|
| A3-B01 | Afzonderlijke directory docs/historisch/DVK-RPA-A3/. |
| A3-B02 | Exact zes historische bestanden. |
| A3-B03 | Drie definitieve modules byte-identiek, manifest 3/3 geslaagd. |
| A3-B04 | Ruwe logs lokaal intact; alleen privacygecontroleerde reconstructie publiceren. |
| A3-B05 | W2 via exacte commit en reconstructiebeschrijving, geen duplicatie. |
| A3-B06 | Geen operationele code- of pakketwijzigingen. |
| A3-B07 | Historische documentatie-index in dezelfde PR aanvullen. |
| A3-B08 | A4.3-planning in dezelfde PR duurzaam vastleggen. |

Codex rapporteerde 1.802 lokale regressietests geslaagd (181,13 s), geslaagde privacy- en hashcontrole en intacte oorspronkelijke A3- en W2-omgevingen. Geen nieuwe A3-proef of exports. Beide CI-workflows niet gestart wegens padfilters; opdrachtgever accepteerde dit expliciet voor deze archiefwijziging. CI niet van toepassing, niet groen. Distributieverificatie volgt bij A4.4.4. Historische bewijsbeperkingen staan in ACCEPTATIE.md. A4.4.1c formeel afgesloten; PR #82 gemerged op 27 december 2026, mergecommit e4b1e525ac4745f2bb12c06208019b33cdce2de2. Codex bevestigde dat de historische branch op GitHub verwijderd was en heeft de lokale branch veilig verwijderd; archiefcheckout behouden in detached HEAD. Drie oorspronkelijke A3-modules opnieuw byte-identiek bevonden volgens Codex. Administratief restpunt afgesloten.

## A4.4.2 — Broncontracten en publicatie

A4.4.2a en A4.4.2b formeel geaccepteerd op 27 december 2026. Baseline main `e4b1e525ac4745f2bb12c06208019b33cdce2de2`; technische oplevercommit [320cdf525ddcc002582eec2b5da06d3693a6b711](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/commit/320cdf525ddcc002582eec2b5da06d3693a6b711), branch `codex/dvk-a4-rpa-integration`, [draft-PR #83](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/83). Geen afzonderlijke merge. Functionele praktijkacceptatie integraal tijdens A4.5.

### Technische besluiten

| ID | Geaccepteerde en gerapporteerde realisatie |
|---|---|
| BP-B01 | Centrale contractmodule export_contracts.py: 30 algemene en 9 aanvullende RPA-headers. |
| BP-B02 | Afzonderlijke export_metadata.py. |
| BP-B03 | .dvk-export-metadata.json in geconfigureerde exportmap. |
| BP-B04 | SHA-256 over vijf oorspronkelijke CSV-bestanden. |
| BP-B05 | Ongeldige metadata buiten herstel: actualiteit onbekend, geldige CSV-import mogelijk. |
| BP-B06 | Onbewezen exportmoment en seizoen blijven onbekend. |
| BP-B07 | Dubbele Leden-code als persoonsgerichte ERROR, ook identieke regels. |
| BP-B08 | Consistente persoonsisolatie in operationele beoordelingsroutes. |
| BP-B09 | Vijf- en zesbestandsherstelregisters ondersteund. |
| BP-B10 | Optionele, achterwaarts compatibele metadata in opgeslagen kandidaatcontext. |

### Uitvoeringsvoorwaarden

| ID | Bewijs volgens Codex |
|---|---|
| UV-01 | Nulmeting 1.802 tests geslaagd vóór wijziging. |
| UV-02 | Gewijzigde verwachtingen onderbouwd door header- en uniciteitsregels; geen tests verwijderd. |
| UV-03 | Metadata en CSV gecontroleerd binnen beschermde leesactie, inclusief planningsstart. |
| UV-04 | Zes vervangingsstappen en herstel getest; bestaande Windows- en Ubuntu-CI geslaagd. |

### Technische acceptatiecriteria

Alle onderstaande criteria zijn volgens Codex behaald op de technische oplevercommit; opdrachtgever heeft de technische oplevering geaccepteerd.

| ID | Criterium en bewijs |
|---|---|
| AC-01 | Centrale 30+9 definitie; test_selection, verdeling 16/3/6/7/7. |
| AC-02 | Beide profielen; test_each_header_and_empty_values. |
| AC-03 | Volgorde en extra kolommen; test_profile_alias_and_order en extra-kolomtests. |
| AC-04 | Teamsoort en Speeldag verplicht; Teams-headertests. |
| AC-05 | Dubbele Leden-code uitgesloten; duplicaat-, kandidaat-, populatie- en roosteridentiteitstests. |
| AC-06 | Overige personen verwerkbaar; test_duty_control_isolates_bad_dates_missing_ids_and_orphan_row_numbers. |
| AC-07 | B-02, classificatie, uren en prioritering; bestaande regressies. |
| AC-08 | Gemeenschappelijke validatie/publicatie; test_rpa_and_manual_share_the_same_boundary. |
| AC-09 | Originele bytes; test_manual_original_bytes_and_unknown_dates. |
| AC-10 | Integraal herstel CSV en metadata; test_restore_including_preexisting_metadata en procesonderbrekingstests. |
| AC-11 | Onbetrouwbaar herstel blokkeert import; beschadigde kopie, register en marker. |
| AC-12 | Oude sets zonder metadata en oude opgeslagen context leesbaar. |
| AC-13 | Onbekende actualiteit niet als bekend; ongeldige metadata, hashes, aantallen en seizoensgrenzen. |
| AC-14 | Publicatie laat actieve planning en geladen context intact; publicatie-, planning- en hervattests. |
| AC-15 | Configureerbare locaties en platformvoorzieningen; bestaande tests. |
| AC-16 | Volledige lokale regressiesuite 1.875 geslaagd, 0 mislukt. |
| AC-17 | Beide ongewijzigde CI-workflows geslaagd. |
| AC-18 | Geen operationele RPA of nieuwe runtimeafhankelijkheden; diffcontrole. |

Bewijs: code/Prototype/tests/test_a4_export_contracts.py en test_a4_export_metadata.py plus bestaande regressies. Codex rapporteerde 1.802 tests bij nulmeting (178,99 s), 1.875 definitief (181,99 s), netto +73; zeven tussentijdse fixturefouten en een syntaxfout gericht opgelost. Geen extra risicobeheersproces. [DVK Prototype Tests](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/52153657690) en [DVK Windows x64](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/52153657655) beide onafhankelijk in GitHub bevestigd als completed/success op de technische commit. PR-head, base, draft-status en lijst van 32 gewijzigde bestanden gecontroleerd; operationele patches ingezien. Lokale tests, privacycontrole en lokale omgevingen niet onafhankelijk herhaald; Codex rapporteerde intacte omgevingen en geen gevoelige toevoegingen. Live Sportlink-controles overgeslagen volgens bestaande workflowvoorwaarden.

Vervolginterfaces: required_columns, rpa_columns, missing_columns, validate_export_bytes, validate_export_set, ExportSetValidation, destination_state, publish_export_set, recover_export_set, ExportMetadata en read_export_metadata. Praktijkbewijs kolomselectie volgt A4.4.3; proces/UI/runtime/distributie A4.4.4; integrale technische verificatie A4.4.5 en praktijkacceptatie A4.5. Praktische Windows-verificatie blijft open. A4.4.2c documentaire vastlegging in dezelfde draft-PR; eindcontrole en formele afsluiting volgen. Geen merge.

## A4.4.3 — Operationele RPA-component

### Acceptatie en herleidbaarheid

A4.4.2c formeel geaccepteerd en A4.4.2 afgesloten op 27 december 2026, documentaire commit `46265cf48aec9c2a6c2152736f419079ff638445`, CI 52156977682 en 52156977684 geslaagd. A4.4.3a read-only inventarisatie en ontwerp geaccepteerd; A4.4.3b technisch geaccepteerd op `08d12d8bfd7930529f5a14c0c2c9167813613052` (1.952 tests, 77 nieuwe; CI 52165548513 en 52165548520). A4.4.3c formeel technisch en praktisch geaccepteerd door Johan op 28 december 2026 op [fb53ee20f54a3f598e7e54af2e0f86b8c720e44c](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/commit/fb53ee20f54a3f598e7e54af2e0f86b8c720e44c), branch codex/dvk-a4-rpa-integration, main e4b1e525ac4745f2bb12c06208019b33cdce2de2, draft-PR #83. A4.4.3d documentaire vastlegging; eindcontrole en documentaire acceptatie volgen. Geen merge.

### Geaccepteerde ontwerpbesluiten

| ID | Besluit |
|---|---|
| RPA-B01 | Twee operationele modules rpa_export.py en rpa_sportlink.py, onafhankelijk van historische A3/W2-code. |
| RPA-B02 | Synchrone Playwright-aansturing, hergebruik bewezen A3-navigatie. |
| RPA-B03 | Aanroeper levert poging-ID en tijdelijke werkmap. |
| RPA-B04 | Centrale rpa_columns() is enige selectiedefinitie. |
| RPA-B05 | Expliciet selecteren, deselecteren en volledige selectie controleren. |
| RPA-B06 | Actueel Amsterdam-seizoen en grenzen bepalen, controleren en zo nodig corrigeren. |
| RPA-B07 | Exportmoment is voltooiing laatste oorspronkelijke download. |
| RPA-B08 | Bestaande individuele en integrale DVK-validatie met RPA-profiel. |
| RPA-B09 | Voortgangs- en afbreekcallbacks, compact resultaatobject. |
| RPA-B10 | Alleen tijdelijke overdracht; publicatie later via bestaande DVK-route. |
| RPA-B11 | Gelokaliseerde lazy Playwright-afhankelijkheid; synthetische tests. |
| RPA-B12 | Onbewezen selectors gericht praktisch verifiëren. |
| RPA-B13 | Betrouwbare schermtelling nul en geldige header-only CSV toegestaan; mismatch of onbetrouwbare telling blokkeert. |
| RPA-B14 | Succesvolle overdracht vereist correcte afmelding en technische opruiming. |
| RPA-B15 | Kolompersonalisatie en CSV-export zijn afzonderlijke Sportlink-handelingen. |
| RPA-B16 | Eén gemeenschappelijke personalisatie- en exportfunctie voor alle vijf exports. |
| RPA-B17 | Alleen verschillen corrigeren; volledige eindselectie verifiëren. |
| RPA-B18 | Geen afzonderlijke inhoudelijke tabelcontrole; wachten op toepassing en CSV valideren. |

### Implementatie en praktijkcorrectie

A4.4.3b introduceerde ExportAttempt, run_export_attempt(), RpaAttemptResult en to_dict(), voortgang en coöperatief afbreken, geïsoleerde zichtbare lokale Chrome, één interactieve login, vijf opeenvolgende exports, tijdelijke oorspronkelijke bytes en bestaande validatie. Geen publicatie, bronvernieuwing of planningwijziging. Eerste praktijkpoging vanuit Codex stopte bij CHROME_START_FAILED; rechtenfouten bij lokale processtart. Reguliere macOS-terminal startte Chrome wel zonder beveiligingsvoorzieningen uit te schakelen. De volgende poging bereikte Leden maar stopte gecontroleerd met NO_EXPORT_CONTROL: A4 verwarde personalisatie en export. A3 gebruikte onthouden kolommen. Screenshots en gerichte inspectie brachten twee technische personalisatievarianten aan het licht: Leden tabelrijen met Pas toe; overige vier lijstregels met Pas toe en Sla op. Gemeenschappelijke functie leest en corrigeert selectie, controleert volledige eindtoestand, wacht op toepassing, opent afzonderlijk Tabelgegevens exporteren / Exporteer tabel / Download. Hoofdselectievakje onderscheiden, rijvolgorde opnieuw identificeren, ambiguïteit en onbedienbare gewenste kolommen blokkeren. Geb. dat. ondersteund. Afmelding uitgebreid met vertrouwd identiteitsdomein, aanvullend afmeldformulier en terugkeer naar aanmeldformulier. Correctie uitsluitend in code/Prototype/dvk/rpa_sportlink.py en code/Prototype/tests/test_rpa_sportlink.py. Centrale contracten, historische A3 en workflows ongewijzigd.

### Automatische verificatie

Codex rapporteert 108 gerichte tests, 1.983 volledige regressietests geslaagd in 173,58 s (+31 ten opzichte van 1.952). Eerdere Streamlit-time-out: afzonderlijke test daarna geslaagd in 3,46 s, volledige herhaling geslaagd zonder wijziging verwachtingen of tijdslimieten. Beide CI-runs op exacte acceptatiecommit onafhankelijk door ChatGPT bevestigd: [Prototype Tests](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/52339023608), [Windows x64](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/52339023539). RC-01–22 technisch afgedekt volgens eerdere componentoplevering en aanvullende correctie; echte uitzonderingssituaties niet allemaal praktisch opgetreden. ChatGPT heeft lokale tests niet herhaald.

### Integrale macOS-praktijkproef

Codex-rapport 28 december 2026, poging c7abce4c176246d990e7d786509fe3d3, start 18:23:27 CET, macOS ARM64, reguliere Terminal, Python 3.13.15, Playwright 1.66.1, Greenlet 3.5.6, Chrome 159.0.8154.58 bij inrichting. Exacte gepushte acceptatiecommit. Eén login, geen handmatige tussenkomst, retries of hervattingen. Duur 142,48 s inclusief login, 86,95 s na bevestigde login; geen prestatienorm.

| Export | Beginselectie (gereconstrueerd) | Toegevoegd | Verwijderd | Eindselectie | Schermtelling/CSV-records |
|---|---:|---:|---:|---:|---:|
| Leden | 16 | 1 | 1 | 16 | 664 |
| Functies | 6 | 1 | 4 | 3 | 136 |
| Commissies | 5 | 2 | 1 | 6 | 146 |
| Teams | 6 | 2 | 1 | 7 | 462 |
| Overzicht per periode | 7 | 1 | 1 | 7 | 664 |
| Totaal | 40 | 7 | 8 | 39 | 2072 |

Alle vijf individuele en integrale RPA-validaties geslaagd, nul signalen, oorspronkelijke bytes en SHA-256 onderling gecontroleerd. Resultaatobject en JSON, relatieve paden, tijdzonebewust exportmoment 28-12-2026 18:25:47,204752 CET, seizoen 2026/2027 en grenzen 01-07-2026–30-06-2027 bevestigd. Geen publicatiemoment gefingeerd. Beginselecties afgeleid uit correcties en eindselectie; afzonderlijke gecorrigeerde veldnamen niet uit aggregaatlog reconstrueerbaar. Geen vaste extra kolommen aangetroffen.

Johan had seizoen 2025/2026 voorbereid en meldde dat Sportlink bij nieuwe login doorgaans zelf actueel seizoen voorselecteert. Beginseizoen niet afzonderlijk gelogd; actieve correctie afwijkend seizoen dus niet praktisch bewezen, wel automatisch afgedekt. RP-06 vereist juiste periode en grenzen, beide bevestigd. Zelfstandige correctievoorziening blijft behouden.

Afmelding en terugkeer aanmeldformulier geslaagd, geen herkende restprocessen, geen tijdelijke profielen of proefexports achtergebleven, nul opruimfouten. Operationele bronbestanden, metadata, historische exports, planning/database en locaties volgens nul- en eindmeting ongewijzigd. Geen echte CSV's, persoonsgegevens, authenticatiegegevens, screenshots of traces in Git. Afgeschermd lokaal acceptatielog terminal-02.log, SHA-256 volgens Codex a9be41eda1a85ffde321dc0ced1a9587fb626a93118a8bf47a666515959c96df; niet gepubliceerd of onafhankelijk door ChatGPT ingezien. Git-auteursidentiteit automatisch lokaal gekozen; geen herschrijving geschiedenis, aandachtspunt toekomstige commits.

### Praktijkacceptatie

| ID | Bewijs | Resultaat |
|---|---|---|
| RP-01 | Koude start exacte commit, unieke poging | Geslaagd |
| RP-02 | Eén interactieve login | Geslaagd |
| RP-03 | Vijf automatische exports | Geslaagd |
| RP-04 | 39 gewenste kolommen geverifieerd | Geslaagd |
| RP-05 | 15 correcties verdeeld over vijf exports | Geslaagd |
| RP-06 | Actueel seizoen en beide grenzen | Geslaagd |
| RP-07 | Individuele en integrale RPA-validatie | Geslaagd |
| RP-08 | Tijd, seizoen, aantallen, hashes, resultaatobject | Geslaagd |
| RP-09 | Oorspronkelijke bytes behouden | Geslaagd |
| RP-10 | Afmelding en browsersluiting | Geslaagd |
| RP-11 | Operationele toestand ongewijzigd | Geslaagd |
| RP-12 | Opruiming en privacy | Geslaagd |

Alle 18 ontwerpbesluiten en 12 praktijkcriteria expliciet geaccepteerd door Johan. Lege exports, afbreken, vaste extra kolommen, onverwachte kolomstructuur en actieve afwijkende seizoenscorrectie niet praktisch opgetreden; automatische dekking blijft. Geen aanvullende praktijkproef vereist voor deze componentacceptatie. Praktische Windows-verificatie blijft later; groene Windows-CI is geen interactieve praktijkproef. A4.4.4 omvat procesbeheersing, UI, runtime/installatie, distributie en bestaande publicatie-integratie; A4.4.5 integrale technische verificatie; A4.5 integrale functionele acceptatie inclusief veiligheid/afbreken. Geen operationele release of merge door deze acceptatie.

## A4.4.4 — Integratie, praktijkverificatie en UI-acceptatie

A4.4.3d formeel geaccepteerd en A4.4.3 afgesloten; documentaire commit 63a6212445b023a0035cae6281a081861e8c7294, CI 52350533911 en 52350533691 geslaagd. A4.4.4a read-only inventarisatie en 15 INT-besluiten geaccepteerd. A4.4.4b technisch geaccepteerd op b9fbec8a79080c8902e4198a7c227ca472be2a29 (tree c7daf9a37fd7035cf6e1aef46c3517436fc790d5), 2.016 regressietests, 39 afzonderlijke macOS-distributietests, CI 52379231533 en 52379231553 geslaagd. Branch codex/dvk-a4-rpa-integration, main e4b1e525ac4745f2bb12c06208019b33cdce2de2, draft-PR #83. Geen merge.

### Integratiebesluiten en technische bewijsvoering

| ID | Geaccepteerd besluit |
|---|---|
| INT-B01 | Worker in dezelfde Python-runtime. |
| INT-B02 | Procesoverschrijdende exclusiviteit, ook tijdens bevestiging. |
| INT-B03 | Gescheiden beheer- en pogingmappen. |
| INT-B04 | Atomische, versiegebonden JSON-registraties. |
| INT-B05 | Onafhankelijke eigenaarbewaking door supervisor. |
| INT-B06 | Coöperatief afbreken en gerichte geforceerde beëindiging indien nodig. |
| INT-B07 | UI-verversing circa één seconde. |
| INT-B08 | Bestemmingstoestand bij start vastleggen. |
| INT-B09 | Onafhankelijke resultaatverificatie en hercontrole vóór publicatie. |
| INT-B10 | Bevestigde publicatie afwikkelen of herstellen, geen afbreken midden in transactie. |
| INT-B11 | Veilige afwikkeling bij serververlies. |
| INT-B12 | Historie laatste tien pogingen. |
| INT-B13 | Playwright 1.66.1 reguliere runtime, lokale Chrome. |
| INT-B14 | Gerichte overname macOS I3-distributievoorzieningen. |
| INT-B15 | Windows-installatie in W3, praktische Windows-verificatie na A4. |

Nieuwe modules rpa_application, rpa_process, rpa_platform, rpa_windows, rpa_state, rpa_worker en rpa_ui. macOS eigen procesgroepen; Windows Job Objects (worker vóór uitvoering toegewezen). Coöperatieve controle circa 0,1 s, grace 15 s, verificatie 5 s; voorlopige instellingen, geen gegarandeerde afwikkeltijd. Onbevestigde beëindiging blokkeert vrijgave. Controleregistraties onder RPA-Work; onafhankelijke verificatie van vijf bestanden, hashes, aantallen, signalen, seizoen, tijd en bestemming. Bestaande publicatietransactie en herstel hergebruikt. Geen automatische publicatie, bronvernieuwing of wijziging van planning. Zes UI-toestanden; handmatige route behouden. Playwright vastgepind; macOS-proefdistributie voor ARM64 en x86_64 met 35 vastgepinde pakketten per architectuur, wheel-hashes en uitsluiting van historische code, exports, venvs en sessiegegevens. Geen reguliere release of zelfstandige installatie uitgevoerd. I3-broncommit 86c434c05823d2a238245be3390fed99e06b64c8; PR #78 ongemoeid. Windows-distributiepraktijk blijft open.

INT-01–24 technisch geaccepteerd: 01 expliciete start; 02 zelfde runtime; 03 bedienbaarheid; 04 exclusiviteit; 05 navigatie/sessie; 06 zes toestanden; 07 afbreken; 08 geforceerde beëindiging; 09 eigenaarverlies; 10 blokkeren bij onbevestigde beëindiging; 11 resultaatverificatie; 12 gewijzigde bestanden/bestemming blokkeren; 13 expliciete publicatie; 14 verwerpen; 15 herstel; 16 actualiteit versus geladen context; 17 handmatige route; 18 historie; 19 ontbrekende runtime; 20 Playwright-pin; 21 distributie binnen platformafbakening; 22 regressie; 23 beide CI; 24 geen impliciete publicatie/lading/planningwijziging. 33 nieuwe regressietests, 172 gerichte tests (subset); twaalf aanvankelijke regressies door onbedoeld CSV-laden bij actualiteitsweergave gecorrigeerd, bestaande verwachtingen behouden.

### A4.4.4c — Praktijkacceptatie

Johan accepteerde A4.4.4c formeel op 29 december 2026 op de ongewijzigde technische commit b9fbec8a79080c8902e4198a7c227ca472be2a29. Codex-rapportage en gebruikerswaarnemingen vormen het lokale bewijs; ChatGPT controleerde GitHub-head en CI onafhankelijk. Geïsoleerde macOS ARM64-proef, Python 3.13.15, Streamlit 1.68.0, Playwright 1.66.1, Chrome 159.0.8154.58, reguliere Terminal, afzonderlijke database/configuratie, synthetische uitgangsexports en echte interactieve Sportlink-aanmelding. Geen operationele API-configuratie.

| Poging | Scenario | Uitkomst |
|---|---|---|
| 1 | Normale export, tweede tabblad, verversen | Verworpen; 184,4 s |
| 2 | Integrale publicatie en expliciete bronvernieuwing | Gepubliceerd; 142,6 s |
| 3 | Afbreken tijdens aanmelden | CANCELLED; 0,56 s |
| 4 | Afbreken tijdens verwerking (Commissies) | CANCELLED; 2,69 s |
| 5 | RPA-Chrome sluiten | CANCELLED, LOGOUT_FAILED; klikmoment onbekend |
| 6 | DVK-browser sluiten en heropenen | Zelfde poging, vijf exports, verworpen; 180,4 s |
| 7 | Gecontroleerde serverstop | OWNER_LOST; 2,83 s |
| 8 | Abrupt serververlies | OWNER_LOST; 0,44 s |

Drie volledige exportreeksen, vijf onderbrekingen. Leden 664, Functies 136, Commissies 146, Teams 462, Overzicht per periode 664; totaal 2.072, nul meldingen. Seizoen 2026/2027. Ronde 1: exclusiviteit ook bij bevestiging, voortgang, tweede tabblad en verversen bewezen; verwerping laat oorspronkelijke set intact. Ronde 2: actieve planning 4–10 januari 2027; vijf oorspronkelijke CSV's byte-identiek, hashes en metadata correct, export 28-12-2026 23:18:49 CET, publicatie 23:21:59 CET, seizoen 01-07-2026–30-06-2027. Controlehashes actieve planning, geladen broncontext en functieclassificatie ongewijzigd na publicatie. Expliciete bronvernieuwing 23:24:25 CET: vijf bestanden en metadata geladen, planning/configuratie behouden. Handmatige synthetische import: vijf oorspronkelijke bytesets correct, herkomst manual, exportmoment onbekend, geladen context/planning behouden. Ronde 3: eigen processen en pogingmappen opgeruimd, geen gedeeltelijke publicatie, historie acht, exclusiviteit vrij. Abrupt eigenaarverlies gedetecteerd na 0,037 s. Tijden waargenomen, geen prestatienormen. Bij handmatig sluiten Chrome is serverzijdige afmelding niet bevestigd; lokale afwikkeling wel geslaagd.

| IP | Praktisch acceptatiecriterium | Oordeel |
|---|---|---|
| 01 | Geïsoleerde start | Geslaagd |
| 02 | Begrijpelijke UI en handmatige route | Geslaagd |
| 03 | Expliciete start | Geslaagd |
| 04 | Eén aanmelding, vijf exports | Geslaagd |
| 05 | Voortgang en bedienbaarheid | Geslaagd |
| 06 | Navigatie, verversing, sessiewisseling | Geslaagd |
| 07 | Exclusiviteit inclusief bevestiging | Geslaagd |
| 08 | Gevalideerd resultaat | Geslaagd |
| 09 | Verwerping en opruiming | Geslaagd |
| 10 | Expliciete publicatiebevestiging | Geslaagd |
| 11 | Oorspronkelijke CSV-bytes | Geslaagd |
| 12 | Metadata en actualiteit | Geslaagd |
| 13 | Geladen context en planning behouden | Geslaagd |
| 14 | Expliciete bronvernieuwing | Geslaagd binnen API-afbakening |
| 15 | Handmatige import | Geslaagd |
| 16 | Afbreken bij login en verwerking | Geslaagd |
| 17 | RPA-Chrome sluiten | Geslaagd met afmeldbevinding |
| 18 | DVK-browser sluiten | Geslaagd |
| 19 | Serverstop en abrupt verlies | Geslaagd |
| 20 | Eigen procesketen | Geslaagd, mede automatisch bewijs |
| 21 | Overige processen beschermd | Geslaagd binnen meetbereik |
| 22 | Tijdelijke bestanden, historie, exclusiviteit | Geslaagd |
| 23 | Operationele omgeving ongewijzigd | Geslaagd binnen bestandskenmerkencontrole |
| 24 | Privacyveilige bewijsvoering | Geslaagd |

Geen interactieve Windows-proef, zelfstandige A4-installatie, werkelijk geforceerde beëindiging van vastgelopen Chrome of afzonderlijke netwerkmeting; automatische tests blijven bewijs voor geforceerde beëindiging, beschadigde registraties, gelijktijdige bevestiging en transactieonderbrekingen. Werkelijke API-responsen niet beproefd. Operationele bestanden gecontroleerd op kenmerken, geen inhoudelijke inspectie van persoonsgegevens. Geen persoonsgegevens, ruwe logs of exports in Git.

### A4.4.4c-add — UI-correctie en schermacceptatie

Technische en functionele acceptatie door Johan op 29 december 2026 op 50e532525e5331054236f4e5f2e9963b33e1b95b. Alleen code/Prototype/dvk/rpa_ui.py, code/Prototype/streamlit_app.py en nieuw tests/test_rpa_ui.py gewijzigd. 40 gerichte tests, vijf nieuwe UI-tests, 2.021 volledige regressietests; CI 52547986501 en 52547986500 geslaagd op exacte commit, onafhankelijk gecontroleerd door ChatGPT. Onderliggende RPA-, publicatie-, metadata-, planning- en installatielogica ongewijzigd.

| Besluit | Geaccepteerde realisatie |
|---|---|
| UI-B01 | Automatisch ophalen en handmatig verwerken expliciet benoemd. |
| UI-B02 | Instructie: alle vijf exports, eenmaal aanmelden. |
| UI-B03 | Nederlandse lokale datum/tijd inclusief seconden; metadata intact. |
| UI-B04 | Compacte tabel, Publiceren en Verwerpen naast elkaar. |
| UI-B05 | Verkorte doelmap, volledig pad via vraagteken door Johan bevestigd. |
| UI-B06 | Begrijpelijke melding afgebroken poging en niet-bevestigde afmelding; technische registratie behouden. |

Drie synthetische schermtoestanden Gereed, Wacht op bevestiging en Beëindigd gezamenlijk beoordeeld aan de hand van screenshots; alle zes besluiten geaccepteerd. Geen herhaling van acht echte pogingen nodig wegens uitsluitend presentatiewijzigingen. Bekende API- en versie-informatiemeldingen van proefomgeving geen blokkade. Codex meldde eerdere praktijkdatamap niet meer aanwezig op geregistreerd pad; nieuwe synthetische schermproef ruimt bij normale stop automatisch op (getest). Definitieve lokale stop/opruiming nog door Codex te bevestigen; geen claim van volledige verwijdering van alle lokale gegevens.

### Herbevestigd functioneel ontwerp en vervolg

Johan bevestigde expliciet dat publicatie de actieve planning niet reset. Een planner kan tijdens een sessie ontdekken dat iemand inmiddels is ingeroosterd, waardoor open roosterdiensten en openstaande vrijwilligersuren veranderen. Actualisering van Overzicht per periode (CSV) en Sportlink Vrijwilligers (API) moet mogelijk blijven zonder verlies van planningswerk. Ophalen, publiceren en expliciete bronvernieuwing blijven afzonderlijke handelingen; publicatie laat geladen context en planning intact. Waarschuwing blijft: “Publiceren vervangt de vijf bestaande exportbestanden. De geladen broncontext en actieve planning blijven ongewijzigd.” Geen aanvullende inventarisatie of ontwerpwijziging. Volledige historische reconstructie onafhankelijk van CSV's is niet afzonderlijk bewezen en wordt niet geclaimd.

A4.5 toetst expliciet de samenhang van gewijzigde vrijwilligersuren en inroosteringen tijdens actieve planning, echte API-responsen en het afgesproken bronaanroepgedrag. A4.4.5 integrale technische verificatie volgt pas na documentaire acceptatie van A4.4.4d. A4.5, praktische Windows-verificatie en W3 blijven open; geen operationele vrijgave of merge. A4.4.4d documentaire eindcontrole en acceptatie volgen.


## A4.5 — Geldend herontwerp (geaccepteerd 30 december 2026)

Dit besluit vervangt de eerdere bediening onder Databronnen, de afzonderlijke publicatiebevestiging en afzonderlijke bron- of vrijwilligersvernieuwing (onder meer F1–F3, F14 en de eerdere herbevestiging aan het einde van A4.4.4d). Die passages blijven uitsluitend historisch bewijs. Technische validatie, publicatie, herstel, broncontracten en procesveiligheid blijven gelden.

- Bestaande planning hervatten: geen RPA, publicatie, CSV-inlezing of API-aanroep; opgeslagen context en tijdelijke indelingen behouden.
- Start nieuwe planning: ook voor dezelfde periode mogelijk. Waarschuw vooraf voor verlies van tijdelijke indelingen; expliciete bevestiging autoriseert de integrale verwerking. Eén Sportlink-login, vijf exports, validatie, automatische publicatie, inlezing en beide API's, daarna nieuwe planning zonder tijdelijke indelingen. Geen afzonderlijke vrijwilligersvernieuwing.
- Bestaande planning blijft behouden totdat de nieuwe planning succesvol is gestart; bij afbreken of mislukking blijft het planningswerk behouden. Dit is geen garantie dat een reeds succesvol gepubliceerde exportset bij een latere fout wordt teruggedraaid.
- Handmatige terugvalroute op het planningsstartscherm: vijf bestanden selecteren, valideren en bevestigen; dezelfde integrale planningstart zonder RPA-browser. Geen onbewezen exportmoment of seizoen vastleggen.
- Databronnen is informatie en configuratiebeheer, niet de normale startplaats. Technische historie blijft beschikbaar. Geen Sportlink-writeback.

Aanleiding: op 29 december vernieuwde de afzonderlijke bronactie CSV's en Programma maar niet Vrijwilligers; afzonderlijke roosteractualisering verwijderde een tijdelijke indeling. De waarneming leidde tot het expliciet geaccepteerde herontwerp, niet tot een onbewezen technische oorzaakanalyse.

A4.4.4d en A4.4.5 zijn administratief afgesloten op bestaand bewijs; geen extra technische ronde. Lokale eerdere proefopruiming door Codex gerapporteerd. Zie [A4-acceptatieverslag](DVK-A4-acceptatieverslag.md) voor de integrale acceptatie en beperkingen.
