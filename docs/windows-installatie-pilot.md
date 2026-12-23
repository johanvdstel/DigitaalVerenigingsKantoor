# Windows-installatie en praktijkpilot

**Aanpak geaccepteerd op 23 december 2026.** Zie [W1-acceptatieverslag](W1-acceptatieverslag.md). Dit is een plan, nog geen definitieve installatiehandleiding.

Doel: de CKC Ledendienstplanner zelfstandig met DVK laten werken, niet als softwaretester. Native Windows 11 x86-64. Johan begeleidt installatie, opleiding en acceptatie; de planner heeft geen GitHub of ChatGPT nodig.

| Fase | Inhoud | Status |
|---|---|---|
| W1 | Inventarisatie, compatibiliteitsanalyse en besluiten | Integraal geaccepteerd |
| W2 | Windows-compatibiliteit | Technisch geaccepteerd; zie [W2-acceptatieverslag](W2-acceptatieverslag.md) |
| W3 | Zelfstandige installatievoorziening | Na RPA-bronvernieuwing en Windows-verificatie |
| W4 | Maximale technische verificatie vooraf en releasebesluit | Gepland |
| W5 | Gebruikersmateriaal en operationele voorbereiding (parallel mogelijk) | Gepland |
| W6 | Operationele installatie bij Dennis | Gepland |
| W7 | Opleiding en begeleid gebruik | Gepland |
| W8 | Zelfstandig operationeel gebruik | Gepland |
| W9 | Evaluatie en formele acceptatie | Gepland |

GO-poorten: na W1 technische richting; na W4 geïntegreerde release voor Dennis; na W9 operationele acceptatie. W2 is proportioneel uitgevoerd als één technische opdracht; geen afzonderlijke W2.4-poort. Geen implementatie zonder expliciete opdracht.

Windows-CI, Ubuntu- en macOS-regressies zijn vereist. Onafhankelijke interactieve Windows x86-64-proef heeft voorkeur, maar is geen absolute voorwaarde. Bij ontbreken daarvan expliciet restrisico beoordelen; Johan kan fysiek begeleiden met projectchat op zijn Mac. Direct installeren met actuele CKC-bronnen, zonder synthetische testfase op de computer van Dennis. Eventuele problemen gericht corrigeren; clean re-install mogelijk met behoud of veilige backup van waardevolle lokale gegevens.

Streef naar één nieuwe release met Windows-compatibiliteit en parallel ontwikkelde RPA-bronvernieuwing. Geen BL-13-writeback. Controleer versie/commit, pakketintegriteit, lokale runtime, bronmap, dienstencatalogus, functieclassificatie en afzonderlijke Sportlink-configuratie. Bewaar gegevens en geheimen buiten Git. Controleer normale start/herstart, Edge, performance en schermindeling tijdens gebruik; begeleid nieuwe planning, hervatten, kandidaatbeoordeling, tijdelijk indelen, correcties en no-showmanagement volgens de [gebruikershandleiding](gebruikershandleiding-ledendiensten.md). Leg bevindingen en acceptatie vast. Spreek eigenaarschap, backup/herstel, bronbeheer en pilotduur af vóór ingebruikname.
