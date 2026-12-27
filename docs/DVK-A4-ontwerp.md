# DVK A4 — Integratie RPA-bronvernieuwing

Status 27 december 2026: A4.0, A4.1 en A4.2 geaccepteerd door CKC; A4.3 implementatieplanning, A4.4 uitvoering en A4.5 acceptatie nog open. Dit is een ontwerpcontract, geen bewijs van gerealiseerde functionaliteit. Baseline main ee82d538adf49821e6e3fa7edecad299208a681d (W2, PR #80); release v0.5.0 e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f.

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
