# Windows-installatie en praktijkpilot

**Concept voor de afzonderlijke CKC-pilot na consolidatie.** Maak deze handleiding definitief na verificatie op de Windows-computer van de planner.

**Open vóór de pilot:** de huidige toepassing importeert POSIX-bestandsvergrendeling (`fcntl`) bij het opstarten. De vergrendeling gebruikt ook `os.O_DIRECTORY`. Een normale Windows-Python-installatie kan daardoor de applicatie niet starten. Kies en verifieer vooraf een ondersteunde uitvoeromgeving of een gelijkwaardige Windows-vergrendeling. Behoud de bescherming van gelijktijdige bronlezing en bronvervanging. De Mac-proef geldt als installatiebewijs op macOS.

1. Leg vast welke versie en Git-commit op de pilotcomputer draaien. Houd een bestaande installatie en database intact.
2. Controleer een aparte lokale installatiemap, de Python-omgeving en de Streamlit-startprocedure met de vereisten uit de [technische handleiding](../code/Prototype/README.md).
3. Valideer de eigen exportmap, externe dienstencatalogus, functieclassificatie en lokale Sportlink-instelling. Bewaar operationele gegevens en geheimen buiten Git.
4. Start DVK en controleer de actieve codeversie. Verifieer een nieuwe planning, hervatten, kandidaatbeoordeling, tijdelijk indelen, individuele correctie en bronmeldingen volgens de [gebruikershandleiding](gebruikershandleiding-ledendiensten.md).
5. Leg de werkende stappen, bevindingen en het besluit van de CKC-planner vast. Werk pas daarna de definitieve Windows-instructies bij.

De pilot toetst de bestaande planner. BL-13a en latere RPA-uitvoering hebben eigen besluitmomenten.
