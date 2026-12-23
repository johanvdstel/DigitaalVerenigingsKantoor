# W1 — Acceptatieverslag Windows-compatibiliteit en operationele pilot

**Integraal geaccepteerd door Johan / CKC op 23 december 2026.** Documentaire afsluiting na afzonderlijke merge-toestemming. Geen implementatievrijgave voor W2.

## Baseline en bewijs

- Release v0.5.0: e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f; main: 0a1e3d58e237d7c5474b61e57890c87b59d9e66e. PR #77 gemerged; 1796 applicatietests gedocumenteerd. Exacte main-push-CI niet teruggevonden.
- [PR #78](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/78) blijft draft, head 86c434c05823d2a238245be3390fed99e06b64c8; installer 3 fysiek beproefd op commit 4ff79dd2902ff8ff4acdf4e92c44272d55180e2f. CI #508 eerder groen vastgesteld, niet opnieuw gecontroleerd bij deze afsluiting. I4 operationele acceptatie en I5 afronding niet als voltooid aangemerkt.
- W1.1 baseline, W1.2 documentatiecontext, W1.3 inventarisatie, W1.4 read-only Codex-analyse, W1.5 oplossingskeuze, W1.6 verificatieplan en W1.7 integrale beoordeling geaccepteerd. Analyse betrof statische inspectie van 198 Python-bestanden (107 testbestanden), gericht en niet exhaustief; geen nieuwe tests, live API-aanroepen of codewijzigingen.

## Doelomgeving en besluiten

Windows 11 Home x86-64, Surface Go 3, Pentium Gold 6500Y, 8 GB RAM, circa 36 GB vrij, Edge. Voorlopig geschikt; performance en schermindeling nog onbewezen. Johan heeft een ARM64 Mac met 8 GB en geen eigen Windows-testomgeving. Windows ARM64 valt buiten scope. Python 3.13.17 en Streamlit 1.68.0 zijn voorlopige runtimekeuzes; volledige x64-afhankelijkheden nog te bewijzen.

Native Windows, behoud van alle bestaande bronveiligheids- en herstelgaranties. Vastgestelde blokkades: dvk/sportlink_exports.py importeert fcntl en gebruikt directory-flock/os.O_DIRECTORY; dvk/export_set.py gebruikt os.fchmod en directory-fsync. Platforminterface met behoud van POSIX-gedrag; LockFileEx en portalocker zijn onderzoekskandidaten, geen definitieve keuze. Geen no-op voor duurzaamheid of vereenvoudiging van journal/herstel. Onderzoek ook profielisolatie, padidentiteit, junctions, hardlinks, open bestanden, tzdata, Git-probe en SQLite-locatie. Geen algemene refactor of wijziging CKC-beleid.

## W2 en verificatie

| Werkpakket | Scope |
|---|---|
| W2.1 | Veilige testisolatie en Windows-CI |
| W2.2 | Haalbaarheidsbewijs locking |
| W2.3 | Haalbaarheidsbewijs duurzame publicatie en herstel |
| W2.4 | Review en expliciet technisch ontwerpbesluit vóór integratie |
| W2.5 | Integratie Windows-compatibiliteit |
| W2.6 | Overige noodzakelijke platformcorrecties |
| W2.7 | Integrale Windows-, Ubuntu- en macOS-regressies |
| W2.8 | Technische acceptatie en afsluiting |

Voorlopig aparte Windows-CI-workflow om overlap met PR #78 te beperken. Behoud Ubuntu en macOS-regressies. Bewijs met echte processen: gelijktijdige en geneste lezers, exclusieve schrijver, read-only bronmap, padaliassen, procesbeëindiging, onderbreking vóór/na commit, herstelkopieën, gewijzigde backups, open bestanden en opruiming. Behoud expliciete toestemming en journalblokkade bij onvoltooide publicatie. Gebruik synthetische testdata buiten de operationele computer.

Tijdelijke interactieve x86-64 Windows-omgeving heeft voorkeur; beschikbaarheid, kosten en licentie nog open. Geen absolute voorwaarde voor installatie bij de planner. Bij ontbreken ervan: maximaal vooraf testen, restrisico expliciet beoordelen bij W4, Johan zo nodig fysiek aanwezig met projectchat op Mac. Direct operationele installatie met actuele CKC-bronnen, geen synthetische testfase bij Dennis. Problemen gericht oplossen; schone herinstallatie toegestaan mits bestaande waardevolle gegevens, configuratie en no-showregistraties veiliggesteld blijven. Dennis is gebruiker, geen tester.

## Release en operationele grenzen

Windows-compatibiliteit zelfstandig aantonen; streven naar één nieuwe geïntegreerde release met RPA-bronvernieuwing. Bestaande tag blijft onveranderd. RPA-bronvernieuwing is een parallel traject, geen BL-13-writeback; actuele technische status nog afzonderlijk te verifiëren. Gebruik dezelfde veilige bronpublicatie, tijdelijke downloads, bevoegde authenticatie en handmatige terugval. Geen automatische herlading van actieve planning. Geen onbegrensd uitstel: eventuele scopewijziging afzonderlijk besluiten.

Zelfstandige installatie per gebruiker, zonder GitHub, ChatGPT of ontwikkelkennis; manifest, SHA-256 via vertrouwd kanaal, gehashte runtime, lokale server, eigen procesidentiteit, veilige start/stop, herstel en gefilterde logging. Geen geheimen of echte ledengegevens in Git. Sportlink blijft operationele bron; twee read-only API's; lokale databases niet gesynchroniseerd. Nieuwe planning of bevestigde periodewissel activeert beide API's; gewone handelingen en hervatten niet. Geen automatische Sportlink-writeback. Backup/herstel, operationeel eigenaarschap, bronbeheer en pilotduur vóór ingebruikname afspreken.

Volgende stap na documentaire merge: afzonderlijke W2.1-opdracht en expliciete uitvoeringsvrijgave.
