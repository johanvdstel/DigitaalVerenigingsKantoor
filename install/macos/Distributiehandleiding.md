# DVK v0.5.0 samenstellen en besloten overdragen

1. Werk vanuit de goedgekeurde checkout met de generieke installatiescripts. Zorg dat de lokale Git-tag v0.5.0 beschikbaar is. De bouwer verifieert de volledige releasecommit.
2. Selecteer een actuele bronmap. Controleer volgens de CKC-broncontracten welke velden en bestanden de ontvanger nodig heeft. Neem voor een technische proef uitsluitend de synthetische set.
3. Dubbelklik op **Build-DVK-Distribution.command**. Kies v0.5.0 en de bronmap, controleer de selectie en bevestig met **ja** (hoofdlettergebruik en omringende spaties zijn vrij). Geef exportdatum en herkomst alleen op als ze gedocumenteerd zijn. Voer geen ledengegevens of geheimen in als herkomst.
4. Controleer de archieflijst, versie, commit en samensteldatum. De uitvoer staat in de besloten map `~/Development/DVK-Distributie`, met `-i3-` in de naam en een nieuw volgnummer en een afzonderlijk bestand met SHA-256-checksum.
5. Deel uitsluitend met een bevoegde ontvanger via het afgesproken beveiligde CKC-kanaal. Een regulier ZIP-bestand geeft geen vertrouwelijkheid. Verstrek de checksum via een vertrouwd kanaal en Sportlink-toegang afzonderlijk. Plaats geen pakket op GitHub.
6. Stel bij verouderde bronnen een nieuw pakket samen. Ververs bronbestanden op de gebruikerscomputer via de gebruikelijke lokale werkwijze.

De toegestane bestanden zijn de vijf actuele exports, de optionele historische urenexport en de drie externe configuratiebestanden. Applicatiecode wordt uit de release gelezen. De bouwer neemt geen lokale databases, instellingen, toegangssleutels, venvs of Git-geschiedenis op.

Installer 3 gebruikt het geverifieerde manifest voor de versieweergave in Terminal en voorkomt de lokale Git-aanroep bij de app-versiedetectie. De verpakte applicatiebestanden blijven byte-identiek aan v0.5.0. Zie de [installatiehandleiding](Installatiehandleiding.md) voor de gecontroleerde overgang. Voor een toekomstige applicatierelease staat manifestgebaseerde versie-identificatie in de applicatie zelf open als onderhoudspunt.
