# A4 distributievoorbereiding

Uit I3, PR #78, commit 86c434c05823d2a238245be3390fed99e06b64c8 zijn de drie commandbestanden, dvk_distribution.py, beide runtime-lockbestanden en de twee testbestanden gericht overgenomen. De oude handleidingen zijn buiten deze voorbereiding gehouden. De binding aan v0.5.0 blijft uitsluitend in de historische regressietests. De proefbuild gebruikt een Git-tree en synthetische bronnen. Er is geen installeerbare A4-release.

Leg bij vrijgave de goedgekeurde tag en commit samen vast in VERSION en RELEASE. De builder vervangt UNRELEASED in de starter door dezelfde tag. Controleer dan ook de gebruikersdocumentatie. De installer controleert 35 versies en importeert aanvullend greenlet en playwright.sync_api. De lokale Google Chrome blijft apart. Installeer geen Playwright-browser.

Gebruik ook voor W3 de positieve selectie van applicatiebestanden, manifest- en hashcontrole en een gescheiden runtime en datamap. Neem Playwright 1.66.1 op in de reguliere venv. Sluit A3, werkmappen, browserprofielen, lokale instellingen, historie en authenticatiegegevens uit. Gebruik alleen expliciet goedgekeurde bronbestanden.
