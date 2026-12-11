# I3 — onafhankelijke installatieproef op Intel-Mac

Doelmachine is de bestaande Intel-MacBook met macOS Monterey 12.7.6. Johan voert de proef uit onder regie van ChatGPT, in het bestaande testaccount voor I3-A en I3-C. Gebruik uitsluitend synthetische bronnen en geen Sportlink-toegangsgegevens. Volg de [installatiehandleiding](Installatiehandleiding.md) voor de officiële Python 3.13, checksum en normale Gatekeeper-procedure.

## Vastgelegd resultaat van installer 2

- **I3-A** is fysiek geaccepteerd. Alle 17 criteria zijn geslaagd, inclusief integriteit, automatische detectie van Python 3.13.17, installatie van Streamlit 1.68.0, beide pakketcontroles en de vijf imports.
- **I3-B** is geaccepteerd op basis van technische tests. De aanvullende fysieke onderbrekingsproef is met toestemming achterwege gelaten.
- **I3-C** toonde start en herstart, dubbele start, hervatten, Databronnen, Taakplichtcontrole en Planner in Chrome met synthetische gegevens en zonder Sportlink-toegang. Herinstallatie behield database en gewijzigd bronbestand. Gebruikersinstellingen waren afwezig en zijn technisch getest. De volledig offline fysieke proef is met toestemming achterwege gelaten.
- **I3-C01** is verklaard. Safari 17.6 op Monterey 12.7.6 geeft in StreamlitMarkdown `TypeError: e.keys().toArray is not a function`. `typeof new Map().keys().toArray` gaf `undefined`. Chrome werkte. De standaardbrowser en de runtime blijven gelijk.
- **I3-C02** gaf in Chrome bij de eerste app-render de macOS-melding over ontwikkelaarstools. Installer 3 corrigeert die lokale Git-detectie in de launcher. De aanvullende fysieke acceptatie hieronder staat open.

## Aanvullende fysieke acceptatie met installer 3

1. Maak op Johans ontwikkel-Mac een synthetische bronmap met `python3.13 install/macos/tests/make_i3_sources.py "$HOME/DVK-I3-Synthetisch-i3"`. Kies uitsluitend die map in **Build-DVK-Distribution.command** en controleer versie `i3`, beide locks en toegestane bestanden.
2. Draag ZIP en checksum besloten over naar de Intel-Mac. Controleer de SHA-256 opnieuw en pak uit in een lege map.
3. Stop DVK met Ctrl+C in het oorspronkelijke startvenster. Leg de SHA-256 van de bestaande database naast `streamlit_app.py` en de synthetische bestanden onder `~/Development/DVK-Data/Sportlink-Exports` vast. Neem eventueel aanwezige synthetische instellingen of configuratie in dezelfde vergelijking op.
4. Open **Install-DVK.command** vanuit Finder. Controleer de melding over de overgang naar installer 3, de runtimecontrole en het installatielog. Vergelijk de checksums vóór een nieuwe app-start.
5. Open **Start-DVK.command**. Controleer in Terminal **v0.5.0**, **installer 3** en de volledige releasecommit `e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f`. Laat de standaardbrowser staan. Open Chrome handmatig op `http://127.0.0.1:8765` als Safari een leeg scherm geeft. Open en herlaad de pagina in Chrome en controleer dat er nergens een melding over ontwikkelaarstools verschijnt. Noteer de exacte Chrome-versie via **Over Google Chrome**.
6. Start nogmaals vanuit Finder, controleer de melding over de bestaande eigen instantie, stop met Ctrl+C, start opnieuw en hervat de synthetische planning. Leg de resultaten vast voor functionele acceptatie.

Voer de fysieke onderbrekingstest en volledig offline proef conform het eerdere besluit niet opnieuw uit. Test bij de installatie op Johns Mac eerst zijn standaardbrowser. Gebruik hetzelfde pakket voor Intel en Apple Silicon.
