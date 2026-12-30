# DVK A4 — Integraal acceptatieverslag

**Besluit 30 december 2026:** Johan accepteert A4.5-add en A4.5 integraal. A4.0–A4.4 eerder afgesloten. Applicatiecommit `41a0da7230caeb4d130ee5a4b8492dbff40ba418`, branch codex/dvk-a4-rpa-integration, [PR #83](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/83) open/draft. Baseline main e4b1e525ac4745f2bb12c06208019b33cdce2de2. Geen merge of releasebesluit.

## Ontwerp en technische voorgeschiedenis

Zie [A4-ontwerp](DVK-A4-ontwerp.md) voor A3-archivering, broncontracten, RPA, procesveiligheid, publicatie en eerdere acceptatiecriteria. A4.4.5 administratief afgesloten op bestaand bewijs. Het herontwerp in A4.5 vervangt de eerdere afzonderlijke gebruikershandelingen: hervatten zonder bronaanroepen of integraal vernieuwen en nieuwe planning starten; bestaande tijdelijke indelingen blijven behouden tot succesvolle start. Handmatige terugvalroute beschikbaar. Geen writeback.

## Functionele praktijkacceptatie

Geïsoleerde macOS ARM64-acceptatieomgeving met echte Sportlink-bronnen en beide API's; Python 3.13.15, Playwright 1.66.1, Streamlit 1.68.0. Waarnemingen uit gezamenlijke acceptatie, geen prestatienormen.

| Ronde | Bewijs | Oordeel |
|---|---|---|
| 1 | Hervatten week 4–10 januari 2027: 25 diensten, capaciteit 62, 9 Sportlink, 1 tijdelijk, 52 vrij; annuleren bevestiging zonder Chrome of bronvernieuwing | Geslaagd |
| 2 | Login-timeout 18:39 met behoud oude planning; succesvolle start 19:16, vijf CSV's en beide API's vernieuwd, 9 Sportlink, 0 tijdelijk, 53 vrij; Chrome gesloten | Geslaagd |
| 3 | Tijdelijke indeling opnieuw gemaakt; afbreken tijdens export, historie CANCELLED, niet gepubliceerd, planning niet gestart; bestaande indeling en bronmoment 20:48 behouden | Geslaagd |
| 4A | Bronstatus, metadata, beide API's, historische bron en configuratiebeheer zichtbaar; configuratievervanging niet opnieuw uitgevoerd | Geslaagd |
| 4B | Handmatige route na correctie op f88b77684fe6485223c4bccc30c39efad4aed23c; annuleren behoudt planning, succesvolle start 22:01 vernieuwt vijf CSV's en beide API's, geen RPA-Chrome, herkomst manual, exportmoment en seizoen onbekend | Geslaagd |
| 4C | Kandidaatselectie, tijdelijk indelen, werkvoorraad, ongedaan maken en hervatten zonder nieuwe bronaanroepen; 9 Sportlink, 0 tijdelijk, 53 vrij | Geslaagd |

De login-timeout en een aanvullende CKC-bevestiging bij een latere login zijn waargenomen; geen onbewezen oorzaak vastgesteld. Bij ronde 3 is een tussentijdse succesvolle start expliciet gemeld en de afbreekproef herhaald. Geen persoonsgegevens of ruwe exports opgenomen.

## A4.5-add

Uitgangscommit f88b77684fe6485223c4bccc30c39efad4aed23c; oplevercommit hierboven. Twee applicatiebestanden en zes testbestanden. 2.044 baseline, 9 nieuwe tests, 143 gericht, 2.053 volledig geslaagd (188,16 s), diff-check geslaagd. Beide CI-runs onafhankelijk gecontroleerd op exacte commit: [Prototype 52847040596](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/52847040596), [Windows 52847040583](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/52847040583). Codex rapporteerde 95 identieke applicatiebestanden en 16 ongewijzigde databestanden (hash en mtime).

| UI | Geaccepteerde correctie | Visueel bewijs |
|---|---|---|
| 01 | Integrale succesvolle historie; foutdetails behouden | C |
| 02 | Automatisch/Handmatig | C en D |
| 03 | Handmatige knoppen naast elkaar | B |
| 04 | Tijdelijke indelingen vervallen pas bij succesvolle start | B |
| 05 | Compacte bronstatustabellen en uitklapbare toelichting | C |
| 06 | Rode hervattingsknop | A |
| 07 | Startknop verdwijnt, rode bevestiging en Annuleren naast elkaar; annuleren herstelt start | A |
| 08 | Functionele voortgangs- en resultaatmeldingen | D |

A en B zonder definitieve bevestiging; C toont ongewijzigde bronmomenten 22:01 en acht historische pogingen. D synthetische schermproef: aanmelden, ophalen, vernieuwen, voorbereiden, gestart, mislukt, afgebroken; zeven aanvullende controles door Johan bevestigd, inclusief afwezigheid van behoudmelding zonder bestaande planning. Afbreken in schermproef uitsluitend visueel; echte afbreekwerking eerder geaccepteerd. Geen nieuwe live RPA-poging voor UI-correcties.

## Beperkingen en vervolg

Historische bronstatustabel kapt lange bestandsnaam en bruikbaarheidstekst af; volledige bestandsnaam in toelichting. Aanvaardbare presentatiebeperking binnen acceptatiescope. Kleinere schermen kunnen horizontaal scrollen vereisen. Versie-informatie in acceptatieomgeving niet beschikbaar; buiten UI-pakket. Praktische Windows-verificatie, zelfstandige A4-installatie en W3 blijven vervolgwerk; geen claim van operationele vrijgave. PR #78 ongemoeid. Release v0.5.0 blijft geldend. Lokale acceptatie- en schermproefopruiming volgt afzonderlijk. Documentaire acceptatie, CI op documentaire head, expliciete merge-toestemming en formele A4-afsluiting volgen.
