# DVK — Productieroadmap

**Actuele status 23 december 2026:** W1 integraal geaccepteerd; zie [W1-acceptatieverslag](docs/W1-acceptatieverslag.md) en [Windows-pilot W1–W9](docs/windows-installatie-pilot.md). W2 is technisch geaccepteerd; zie [W2-acceptatieverslag](docs/W2-acceptatieverslag.md). Na documentaire acceptatie en merge eerst RPA-bronvernieuwing verder brengen en onder Windows verifiëren, daarna W3. Native Windows x86-64, behoud bronveiligheid, Windows-CI en macOS-regressies. RPA-bronvernieuwing loopt parallel, met als streven één nieuwe operationele release; geen BL-13-writeback. Onafhankelijke interactieve Windows-proef is wenselijk maar niet verplicht; bij Dennis direct operationele installatie met actuele CKC-bronnen, zo nodig fysiek begeleid door Johan. PR #78 blijft draft; I4/I5 niet als afgerond aangemerkt. Historische voortgangsnotities blijven momentopnamen.

## Actuele koers

Consolidatie (afgerond) → macOS-installatieafronding en Windows-compatibiliteit (technisch geaccepteerd) / vervolgens RPA-bronvernieuwing en Windows-verificatie / W3 → geïntegreerde operationele release en praktijkpilot bij de CKC-planner → BL-13a haalbaarheid → BL-13b begeleide pilot → productiegereedheid → BL-13c beheerde productie-uitvoering.

### Hosting en architectuurbesluit

CKC werkt aan een publieke website in een eigen beheerde hostingomgeving. Het voornemen is DVK daar later onder te brengen als afzonderlijke beveiligde interne applicatie. Ontwerp de scheiding van toegang, gegevens, geheimen, beheer en netwerkbereikbaarheid tussen website en DVK. De publieke website biedt geen toegang tot interne DVK-gegevens. De voorbereide technische uitvraag levert input voor architectuurkeuzes. Antwoorden van de hostingpartner zijn geen voorwaarde voor afronding van de consolidatie.

Hostingtechnologie, databasearchitectuur, IAM-oplossing, containertechnologie en RPA-uitvoeromgeving zijn nog open. Voorbeelden verderop zijn onderzoekskandidaten.

| Productievoorwaarde | Te leveren bewijs |
|---|---|
| IAM | Persoonlijke accounts, rollen, authenticatie, uitgifte en intrekking. Toets toegestane en geweigerde toegang. |
| Gegevensbescherming en AVG | Gegevensstromen en verantwoordelijkheden, grondslag, minimale toegang, bewaartermijnen, passende verwerkersafspraken en beoordeling van DPIA-behoefte. |
| Geheimenbeheer | Beveiligde opslag, beperkte toegang, rotatie en procedure bij blootstelling. |
| Auditregistratie | Herleidbare besluiten en mutaties, beperkte toegang tot auditgegevens en afgesproken bewaartermijnen. |
| Back-up en herstel | Aangewezen eigenaar, hersteldoelen en aantoonbare restoreproef. |
| Operationeel beheer | Monitoring, signalering, incidentafhandeling, beheer van releases en duidelijke support- en overdrachtsafspraken. |

De Windows-pilot betreft de bestaande planner, inclusief beoogde RPA-bronvernieuwing, en gaat vooraf aan BL-13a. BL-13b is de begeleide RPA-pilot. Productiegereedheid en een afzonderlijk akkoord gaan vooraf aan beheerde BL-13c-uitvoering. Toekomstige Sportlink-mutaties vereisen menselijke goedkeuring van de indelingen én een afzonderlijke uitvoerbevestiging. Na uitvoering loopt terugdraaien via bestaande Sportlink-functionaliteit.

**Geldende release:** [DVK Prototype v0.5.0](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/releases/tag/v0.5.0) is functioneel geaccepteerd. De tag wijst naar `e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f`. Nieuwe werkzaamheden vertrekken vanaf gecontroleerd `main`.

**Actuele stand 8 december 2026:** v0.5 integraal geaccepteerd op 9 november; 10A–10A.2 op 26 november; Iteratie 11 Planner Dashboard integraal geaccepteerd op 8 december op codecommit `2d5376d7c223a89e2eac2634d5397debbfc24034`, CI #476 groen. PR #74 inmiddels gemerged; E9F en formele afronding voltooid. Oudere statusnotities zijn historische momentopnamen, geen actuele planning.

## Actuele vervolgvolgorde (8 december 2026)

Consolidatie (afgerond) → macOS-installatieafronding en Windows-compatibiliteit (technisch geaccepteerd) / vervolgens RPA-bronvernieuwing en Windows-verificatie / W3 → geïntegreerde operationele release en praktijkpilot bij de CKC-planner → BL-13a haalbaarheid → BL-13b begeleide pilot → productiegereedheid → BL-13c beheerde productie-uitvoering.

Consolidatie omvat branches, repositorystructuur, verouderde code, tests en historische fixtures, documentatie, lokale omgevingen en GitHub-inrichting. Codex inventariseert read-only en analyseert afhankelijkheden; ChatGPT maakt voorstel; CKC beslist expliciet behouden/archiveren/verwijderen; Codex voert uitsluitend goedgekeurde wijzigingen uit; regressie en passende functionele verificatie; afzonderlijke GO/NO-GO. Geen opportunistische refactoring of ongeautoriseerde testverwijdering. RPA vereist afzonderlijke uitvoerbevestiging; terugdraaien na uitvoering via Sportlink. Geen productieacceptatie of schrijfrechten verleend.

Productieaandachtspunt: circa 2300 oude leden in CKC-export. Onderzoek exportselectie en gevolgen voor historie, taakplicht, huishoudcontext en bronintegriteit; geen wijziging huidige populatieselectie of broncontracten op deze grond.

---

**Historische documentatie / eerdere stand (geldt waar niet vervangen):**

**Status:** richtinggevend kader, geactualiseerd op 27 oktober 2026 na backlogreview; nog geen goedgekeurd technisch ontwerp of aanbestedings-/hostingbesluit.  
**Moment:** na functionele acceptatie van prototype v0.5, met architectuurvoorwaarden die nu al meewegen.  
**Gerelateerd:** [Prototypeplanning](DVK-PROTOTYPE-PLANNING.md) · [Functionele backlog](BACKLOG.md).

De prototypebaseline omvat sinds [PR #38](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/38) een lokaal geaccepteerde Vrijwilligers API-integratie, duurzame planningssessies en No-Show-historie (SQLite-schema 13). [PR #41](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/41) voegde de lokaal geaccepteerde Programma-teamkoppeling en datumverwerking toe; [PR #42](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/42) standaardiseerde de lokale CSV-exportpaden. De Programma-integratie is inmiddels met BL-18/PR #46 functioneel afgerond; de integrale v0.5-acceptatie blijft open. Dit is **geen** productieacceptatie en wijzigt de nog openstaande integrale v0.5-acceptatie of de hieronder beschreven productievoorwaarden niet.

**Prototypevoortgang 2 november 2026:** Iteratie 5 / BL-19 (zelfstandig No-showmanagement) is functioneel geaccepteerd op codecommit `069e5a1388e1b66372062d411b5f44a6a6a5429d` van [PR #61](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/61), nog niet gemerged. Dit wijzigt **geen** productievoorwaarden, verleent geen Sportlink-schrijfrechten en betekent geen integrale v0.5- of productieacceptatie. Hierna volgen Iteratie 6 / BL-22 en integrale v0.5-acceptatie; BL-13 RPA blijft een afzonderlijk vervolgtraject.

## Doel en afbakening

Het prototype bewijst functionele bruikbaarheid. De **productiefase** maakt DVK veilig, beheersbaar, herstelbaar en duurzaam inzetbaar voor bevoegde CKC-medewerkers en vrijwilligers, bij voorkeur in een **gehoste omgeving**. Productie is geen automatische omzetting van de lokale Streamlit-app of SQLite-bestanden.

## Productiewerkstromen

| Werkstroom | Vereisten en te onderzoeken keuzes | Bewijs voor acceptatie |
| --- | --- | --- |
| Hosting en infrastructuur | Beheerde hosting, bij voorkeur binnen EU/EER; netwerksegmentatie, TLS, gescheiden omgevingen (ontwikkeling/test/productie), configuratie en uitrolproces. Cloudprovider en platform nog te kiezen. | Beheermodel, infrastructuurontwerp, deployment- en hersteltest |
| Duurzame database | Relationele database (bijv. PostgreSQL als kandidaat), schema-/datamigraties, transacties, toegangsbeheer, back-ups, herstel en bewaarbeleid. Geen productieafhankelijkheid van lokale prototype-SQLite. | Migratieproef, integriteit, back-up/restore-test |
| Veilige importfunctionaliteit | Beheerde Sportlink API-import en veilige handmatige Excel/CSV-import waar nodig; uploadbeperkingen, schema-/bestandsvalidatie, duplicaatdetectie, bronherkomst, peildatum, staging, expliciete bevestiging en veilige foutafhandeling. | Test met synthetische en gecontroleerde CKC-data, rollback-/foutscenario's |
| API-koppelingen | Vrijwilligers en Programma met veilige authenticatie, secretsbeheer, retries/rate limits, time-outs, bronstatus en monitoring. Behoud Sportlink als bronhouder; schrijfbevoegdheden alleen na apart besluit. | Contract-, integratie- en storingsproeven |
| RPA-uitvoer Ledendiensten (BL-13) | Afzonderlijke browseruitvoer van menselijk goedgekeurde indelingen; Playwright + Python als kandidaat. Veilige sessies/rechten, unieke bronidentificatie, controle op gewijzigde bezetting, voorkomen dubbele invoer, teruglezen, herstel en onderhoud bij schermwijzigingen. Eerst lokale proef en pilot; geen v0.5-writeback. | Positieve BL-13a/b-acceptatie; uitvoer- en herstelproef; eigenaar en handmatige terugvalprocedure |
| Identity management | Persoonlijke gebruikersaccounts; passende authenticatie, MFA voor bevoegde rollen, accountuitgifte, intrekking en herstel; eventueel federatie/SSO onderzoeken. | In-/uitdienst- en toegangsproeven |
| Autorisatie | Rollen en rechten per module en handeling, least privilege, server-side afdwinging, functiescheiding voor gevoelige beslissingen. | Autorisatiematrix en negatieve toegangsproeven |
| Security en privacy | Versleuteling onderweg en waar passend in opslag, secretsbeheer, kwetsbaarhedenbeheer, logging zonder onnodige persoonsgegevens, AVG-grondslag, dataminimalisatie, bewaartermijnen en verwerkersafspraken. DPIA-behoefte beoordelen. | Securityreview, privacybeoordeling, pentest/gerichte beveiligingstests |
| Audit en beheer | Herleidbare mutaties en plannerbeslissingen, auditretentie, monitoring/alarmering, incidentrespons, patchbeheer en gecontroleerde releases. | Auditproef, incident- en beheerprocedures |
| Continuïteit | Beschikbaarheidseisen, hersteldoelen (RPO/RTO), back-ups, restore-tests, operationeel eigenaarschap en support. | Herstel- en overdrachtsoefening |
| Migratie en ingebruikname | Overdracht van relevante duurzame DVK-feiten; géén automatische migratie van demo- of tijdelijke werkvoorraad; datakwaliteit, gebruikersacceptatie, opleiding en gecontroleerde livegang. | Migratieplan, acceptatie en go/no-go |

## Architectuurprincipes die al gelden tijdens v0.5

1. **Scheid domein-/applicatielogica van Streamlit en navigatie.** De UI moet later vervangbaar blijven.
2. **Scheid persistentie via interfaces/repositories.** Databasekeuze mag de beleidsregels niet bepalen.
3. **Scheid bronfeiten, tijdelijke werkvoorraad en duurzame DVK-feiten.** Sportlink blijft bronhouder van feitelijke inroosteringen en eigen urenregistratie.
4. **Read-only richting Sportlink in v0.5.** Productie-writeback is geen impliciete vervolgstap en vraagt afzonderlijke bevoegdheids-, API- en procesbesluiten.
5. **Beveilig autorisatie buiten de UI.** Een verborgen knop is geen toegangscontrole.
6. **Verwerk echte CKC-data zorgvuldig.** In de prototypefase blijven bronbestanden lokaal; geen persoonsgegevens in GitHub, Codex of ChatGPT.

## Voorgestelde productiefasering

| Fase | Resultaat | Besluitpunt |
| --- | --- | --- |
| P0 — Inventarisatie | Gebruikers/rollen, processen, data, volumes, wettelijke en beheervereisten; risicoanalyse. | Scope en eigenaarschap |
| P1 — Architectuurkeuze | Hosting, database, identity provider, integratie- en importontwerp, beveiligingsmodel, kostenindicatie. | Architectuur- en budgetakkoord |
| P2 — Productiebouw | Infrastructuur, database, veilige import, IAM/autorisatie, auditing, beheer en migraties. | Technische gereedheid |
| P3 — Productieacceptatie | Functionele regressie in productieachtige omgeving, beveiligings-/privacytoets, hersteltest en gebruikersacceptatie. | Go/no-go |
| P4 — Gecontroleerde livegang | Dataoverdracht, gebruikersinrichting, monitoring, support en nazorg. | Formele ingebruikname |

## Nog te besluiten

- Hostingprovider, locatie, kosten, contracten en verantwoordelijke beheerorganisatie.
- Identiteitsbron/SSO, MFA-niveau, rollen, beheerders en autorisatiebeleid.
- Definitief databasesysteem en migratie van duurzame feiten.
- Toegestane bronkanalen, bewaartermijnen, importfrequentie en eigenaarschap.
- Privacyrollen, verwerkersovereenkomsten en noodzaak van DPIA.
- Beschikbaarheid, hersteldoelen, support en operationeel budget.
- Scope en uitvoeromgeving van RPA voor Ledendienstindelingen (BL-13); backlogopname gevraagd op 12 oktober 2026, implementatie en productiebevoegdheid nog niet geaccepteerd. Eventuele overige Sportlink-schrijfkoppelingen blijven apart te besluiten.

**Geen productiestap uitvoeren of productiegeschiktheid claimen zonder afzonderlijke toets en expliciet akkoord.**

## Plaats van RPA in de productiefasering

**Voorstel, 12 oktober 2026:** BL-13a start als lokale haalbaarheidsproef na integrale v0.5-acceptatie; BL-13b volgt als kleine pilot onder toezicht. RPA hoeft de eerste read-only productielivegang niet te blokkeren: handmatige Sportlink-invoer blijft mogelijk.

- **P0/P1:** scope, bevoegde planner, rechten, eventuele Sportlink-notificaties, uitvoeromgeving en onderhoudseigenaar onderzoeken; definitieve techniek pas na de proef.
- **P2:** na positief proefresultaat de uitvoercomponent en resultaatregistratie beheerd inbouwen, inclusief veilige herstart en controle op dubbele of inmiddels gewijzigde indelingen.
- **P3:** pilotresultaten, autorisatie, terugleescontrole, gedeeltelijke uitvoering, sessieverloop en herstel toetsen; apart go/no-go voor externe mutaties.
- **P4:** gecontroleerd activeren voor bevoegde planners, met monitoring, support en handmatige terugval.

Deze planning autoriseert geen daadwerkelijke Sportlink-mutaties. Exacte datums en releasenummers zijn nog niet vastgesteld. De uitvoercomponent blijft gescheiden van de DVK-domeinlogica, zodat een later beschikbare schrijf-API onderzocht kan worden zonder het selectiebeleid te vervangen.

**Prototypevoortgang 2 november 2026 — aanvulling:** Iteratie 6 / BL-22 is functioneel geaccepteerd op commit `d0be7dccb31eaeace038bfb867a7c25b2995dd70` in [draft-PR #62](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/62), nog niet gemerged. Het betreft uitsluitend onderhoudbaarheid van bestaande beleidslogica, gedeelde B-02-definitie en reviewbare regelindex; **geen nieuwe productievoorwaarden, beleidswijzigingen, Sportlink-writeback of productieacceptatie**. Hierna volgt de afzonderlijke kleine UI-correctieronde Iteratie 7add, vervolgens integrale v0.5-acceptatie. BL-13 blijft een later afzonderlijk RPA-traject. De eerdere voortgangstekst hierboven is een historische momentopname.

**Statusaanvulling 3 november 2026 — Iteratie 7add:** De kleine UI-correcties in Ledendienst Planning zijn door CKC functioneel geaccepteerd op codecommit `e4d6a9df5c599a47751ea79fa3366dd18ac7b3f5` van [draft-PR #63](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/63), nog niet gemerged. Zie [acceptatieverslag](code/Prototype/DVK-v0.5-iteratie7add-acceptatie.md). Dit is uitsluitend prototypepresentatie en **geen** integrale v0.5-acceptatie, productieacceptatie, nieuwe productievoorwaarde of Sportlink-schrijfbevoegdheid. Integrale v0.5-acceptatie volgt als afzonderlijke mijlpaal; BL-13/RPA blijft later. De langdurige lokale Streamlit-start is een afzonderlijk te onderzoeken technisch aandachtspunt, zonder vastgestelde oorzaak.
