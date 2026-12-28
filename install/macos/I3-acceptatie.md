# I3 — onafhankelijke installatieproef op Intel-Mac

Doelmachine is de bestaande Intel-MacBook met macOS Monterey 12.7.6. Johan voert de proef uit onder regie van ChatGPT, in het bestaande testaccount voor I3-A en I3-C. Gebruik uitsluitend synthetische bronnen en geen Sportlink-toegangsgegevens. Volg de [installatiehandleiding](Installatiehandleiding.md) voor de officiële Python 3.13, checksum en normale Gatekeeper-procedure.

## Vastgelegd resultaat van installer 2

- **I3-A** is fysiek geaccepteerd. Alle 17 criteria zijn geslaagd, inclusief integriteit, automatische detectie van Python 3.13.17, installatie van Streamlit 1.68.0, beide pakketcontroles en de vijf imports.
- **I3-B** is geaccepteerd op basis van technische tests. De aanvullende fysieke onderbrekingsproef is met toestemming achterwege gelaten.
- **I3-C** toonde start en herstart, dubbele start, hervatten, Databronnen, Taakplichtcontrole en Planner in Chrome met synthetische gegevens en zonder Sportlink-toegang. Herinstallatie behield database en gewijzigd bronbestand. Gebruikersinstellingen waren afwezig en zijn technisch getest. De volledig offline fysieke proef is met toestemming achterwege gelaten.
- **I3-C01** is verklaard. Safari 17.6 op Monterey 12.7.6 geeft in StreamlitMarkdown `TypeError: e.keys().toArray is not a function`. `typeof new Map().keys().toArray` gaf `undefined`. Chrome werkte. De standaardbrowser en de runtime blijven gelijk.
- **I3-C02** gaf in Chrome bij de eerste app-render de macOS-melding over ontwikkelaarstools. Installer 3 corrigeert die lokale Git-detectie in de launcher. De aanvullende fysieke acceptatie hieronder is geslaagd.

## Aanvullende fysieke acceptatie met installer 3

1. Gebruik de bestaande synthetische I3-bronmap (hergebruik expliciet overeengekomen voor vergelijkbaarheid). Kies uitsluitend die map in **Build-DVK-Distribution.command** en controleer versie `i3`, beide locks en toegestane bestanden.
2. Draag ZIP en checksum besloten over naar de Intel-Mac. Controleer de SHA-256 opnieuw en pak uit in een lege map.
3. Stop DVK met Ctrl+C in het oorspronkelijke startvenster. Leg de SHA-256 van de bestaande database naast `streamlit_app.py` en de synthetische bestanden onder `~/Development/DVK-Data/Sportlink-Exports` vast. Neem eventueel aanwezige synthetische instellingen of configuratie in dezelfde vergelijking op.
4. Open **Install-DVK.command** vanuit Finder. Controleer de melding over de overgang naar installer 3, de runtimecontrole en het installatielog. Vergelijk de checksums vóór een nieuwe app-start.
5. Open **Start-DVK.command**. Controleer in Terminal **v0.5.0**, **installer 3** en de volledige releasecommit `e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f`. Laat de standaardbrowser staan. Open Chrome handmatig op `http://127.0.0.1:8765` als Safari een leeg scherm geeft. Open en herlaad de pagina in Chrome en controleer dat er nergens een melding over ontwikkelaarstools verschijnt. Noteer de exacte Chrome-versie via **Over Google Chrome**.
6. Start nogmaals vanuit Finder, controleer de melding over de bestaande eigen instantie, stop met Ctrl+C, start opnieuw en hervat de synthetische planning. Leg de resultaten vast voor functionele acceptatie.

Voer de fysieke onderbrekingstest en volledig offline proef conform het eerdere besluit niet opnieuw uit. Test bij de installatie op Johns Mac eerst zijn standaardbrowser. Gebruik hetzelfde pakket voor Intel en Apple Silicon.

## Eindverslag en functionele acceptatie — 12 december 2026

**I3 integraal functioneel geaccepteerd door Johan van der Stel. GO voor I4.**

Geteste installercommit: `4ff79dd2902ff8ff4acdf4e92c44272d55180e2f`.
Applicatierelease: v0.5.0, `e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f`.
Technische verificatie: 1796 applicatietests en 38 distributietests lokaal geslaagd; [CI #507](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/48878118610) groen. Live Sportlink-stappen niet uitgevoerd.

Fysieke configuratie: Intel Core i5 (x86_64), macOS Monterey 12.7.6, Python 3.13.17, Streamlit 1.68.0, Chrome 150.0.7871.125 (officiële x86_64-build).

| Stap | Resultaat |
|---|---|
| 20–21 | DVK gestopt, referentiechecksums vastgelegd, geteste installercommit geselecteerd |
| 22–23 | Synthetisch i3-pakket gebouwd; SHA-256 OK; 100 bestanden, beide runtime-locks, acht bronnen, geen zichtbare database, Git-map of toegangsconfiguratie |
| 24 | Overdracht via Schermdeling; SHA-256 op doelmachine OK |
| 25 | Finder-installatie geslaagd; bestaande runtime en vijf imports geverifieerd; bekende installer-2-launcher vervangen; permanent installatielog aanwezig |
| 26 | Database en alle acht CSV-bestanden vóór nieuwe start byte voor byte behouden (negen identieke SHA-256-waarden) |
| 27 | Terminal toont installer 3 en juiste releasecommit; Chrome start en herlaadt zonder Git- of ontwikkelaarstoolsmelding |
| 28 | Dubbele start herkend, Ctrl+C en herstart geslaagd; normale werking bevestigd |

I3-C02 is functioneel opgelost. I3-C01 blijft een gedocumenteerde browserbeperking: Safari 17.6 mist de benodigde iteratorfunctie. Chrome werkt op de geteste machine, maar meldt dat toekomstige updates macOS 13 of hoger vereisen. Monterey is daarom geen aanbevolen langdurige operationele browseromgeving. De standaardbrowser is niet gewijzigd.

De fysieke onderbrekingsproef en volledig offline proef zijn met toestemming niet uitgevoerd. Internet was beschikbaar; uitsluitend synthetische bronnen, geen live Sportlink-toegang. Instellingen en API-configuratie waren niet aanwezig op de testmachine; behoud daarvan is technisch getest, niet fysiek aangetoond. Geen operationele persoonsgegevens of distributiearchieven worden in GitHub opgenomen.

I4 betreft de operationele installatie bij John op Intel/macOS Tahoe, met besloten distributie van de echte bronbestanden en afzonderlijke veilige overdracht van toegangsgegevens. Test eerst de standaardbrowser. I5 omvat de definitieve documentatie en formele afronding. PR #78 blijft draft en ongemerged totdat afzonderlijk toestemming voor merge wordt gegeven.
