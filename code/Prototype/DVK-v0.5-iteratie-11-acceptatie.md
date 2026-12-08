# DVK v0.5 — Acceptatie Iteratie 11: Planner Dashboard

**Releasevoorbereiding v0.5 (9 december 2026):** Iteratie 11 formeel afgerond; PR #74 gemerged op `b021c268553f89e7d01b2ec6f1e6a9f189bc0837`, CI #489 groen. PR #5 naar `main` is de afzonderlijke releasepoort; versie 0.5.0, merge pas na expliciet akkoord en groene release-CI. Na merge en groene CI op main volgt de versietag en consolidatie. Geen productieacceptatie of Sportlink-schrijfrechten. Oudere statusvermeldingen hieronder zijn historische momentopnamen.

**Functioneel geaccepteerd: 8 december 2026.** PR #74, doelbranch prototype-v0.5. Merge PR #74 en integratie-CI afgerond; release naar main staat nog open. Geen productieacceptatie of Sportlink-schrijfrechten.

## Scope en werking

Ledendiensten biedt Planning, Databronnen en No-showmanagement. Het responsieve dashboard bevat periodebediening, bronstatus, diensten en details, kandidaten en details, wedstrijdcontext, tijdelijke indeling en Planning beoordelen. Kandidaatfocus is onafhankelijk van selectie; na indeling volgt geen automatische dienstwisseling. De vijf KPI's zijn diensten, maximale capaciteit, Sportlink-inroosteringen, tijdelijke DVK-indelingen en vrije capaciteit. Minimumbezetting blijft intern relevant voor BL-20.

Per dienst met maximum M, Sportlink S en DVK D: balksegmenten min(S,M), min(D,max(0,M-S)) en max(0,M-S-D); aggregatie over diensten. KPI's tonen werkelijke aantallen inclusief overbezetting. Bij onbekende bezetting/capaciteit geen misleidende balk. Compacte kop, consistente sortering, jaar bij relevante periodegrenzen, afzonderlijk scrollbare details (reset bij dienstwisseling), herkenbare kleuren, lichte/donkere weergave. Niet-gekleurde KPI-getallen en niet-rechts-uitgelijnde native numerieke kolomkoppen zijn geaccepteerd.

## Bronnen en configuratie

Nieuwe planning (standaard eerstvolgende kalenderweek maandag–zondag) of bevestigde periodewisseling laadt beide API's en lokale bronnen. Annuleren behoudt context; bevestigen beëindigt oude planning en tijdelijke indelingen. Navigatie, normale handelingen, hervatten en procesherstart herlezen geen bronnen. Brongegevens vernieuwen: Programma, actuele CSV's en historische uren. Sportlink-inroosteringen synchroniseren: Vrijwilligers en benodigde ledenbron.

Databronnen beheert Leden.csv, Functies.csv, Commissies.csv, Teams.csv en Overzicht per periode.csv; historische uren afzonderlijk. Eenduidige exportset automatisch herkennen, ambigue handmatig toewijzen. Identieke inhoud onder verschillende namen vooraf weigeren. Expliciete publicatie, bytegetrouw kopiëren, geen verplaatsing. Ongeldige, geannuleerde of onderbroken vervanging beschadigt bestaande set of planning niet; herstel getest, geen algemene multiuser-transactiegarantie. Vervanging vernieuwt actieve planning niet automatisch.

Externe shift_definitions.csv, shift_week_pattern.csv en function_classification.csv: validatie en expliciete bevestiging bij bestaande planning. Bevestigde configuratievervanging beëindigt planning, broncontext en tijdelijke indelingen; gebruiker start zelf opnieuw. Annuleren/afwijzen behoudt situatie. Duurzame revisie en snapshot.

## Geaccepteerde correcties O1–O8

- O1: gelijke relevante beoordelingspopulatie Planner/Taakplichtcontrole op dezelfde peildatum, volledige huishoudcontext vóór selectie. Afwijking en onbetrouwbaarheid afzonderlijk signaleren. Betrouwbare Sportlink-urenverplichting A leidend.
- O2: onderscheid technisch lege respons, niet-operationele of niet-eenduidig gekoppelde wedstrijden, geen bruikbare wedstrijden en onbeschikbare/onbetrouwbare bronnen. Individuele afwijkingen maken niet de gehele planning onbruikbaar.
- O3: Programma-aanvraag ongewijzigd; alleen periode-relevante wedstrijdafwijkingen beïnvloeden planning, overige blijven in diagnostiek. Technische fouten, onbetrouwbare teamlidmaatschappen en onbetrouwbare datums niet zonder meer negeren.
- O4: uitsluitend catalogus bepaalt planbare diensten. Exacte koppeling op taakcode, datum, begin/einde. Afwijkende boekingen behouden, niet toevoegen of dubbel tellen; waarschuwing bij getroffen diensten, catalogus en maximum zichtbaar, Sportlink-bezetting en vrije capaciteit onbekend. Geen kandidaten of nieuwe indelingen daar; overige diensten bruikbaar. Buiten catalogus geraakte tijdelijke indelingen behouden en individueel corrigeerbaar. Correctie in Sportlink of Databronnen.
- O5: unieke officiële teamnaam direct; bij gelijknamige teams expliciete zaterdag/zondag in competitieomschrijving eerst. Beide dagen of geen unieke match bij expliciete dag: onopgelost, geen fallback. Alleen zonder expliciete dag werkelijke lokale wedstrijddag gebruiken. CKC 2 / Algemeen/Zaterdag en 2 / Algemeen/Zondag en Rijnmond Cup-normalisatie behouden. Competitieomschrijving bepaalt identiteit, niet feitelijke wedstrijdtijd. Geen gok; diagnostiek behouden. Vervangt afwijkende afspraak 10A.1.
- O6: uitsluitend dezelfde teamregistratie met Bond, Teamspeler en Spelend lid = Ja kwalificeert volgens B-02. Trainer/coach/begeleider alleen telt niet. Functievrijstellingen blijven, betrouwbare positieve Sportlink A leidend. Buiten zaterdag geldt overlappende thuiswedstrijduitzondering uitsluitend jeugdteam met ouder/verzorger als uitvoerder. Seniorenspeler en zelf uitvoerende jeugdspeler bij overlap uitgesloten. JO/MO/O t/m 20 jeugd; O21/O23/MO23 senior. Zaterdagregels, 12:30, overlapperiode, BL-20 en overige prioriteitsgroepen ongewijzigd. Relevant conflict bij meerdere kwalificerende registraties kan uitsluiten. Geen zelfstandige hercontrole bij bevestiging.
- O7: werkvoorraad datum, dienstnaam, begintijd, stabiele indelingsvolgorde; compacte datum/tijd/dienst/naam en rechts geplaatste individuele correctie, responsief. Overige indelingen intact; capaciteit/KPI bijgewerkt. Geen opslag-, kandidaat- of bronlaadwijziging.
- O8: externe function_classification.csv enige operationele classificatie. Template uitsluitend op verzoek bij ontbrekend bestand, nooit overschrijven. Zonder revisie en planning eerste geldige externe bestand automatisch activeren bij Planner of Taakplichtcontrole, zonder planning/API-aanroep. Ontbrekend/onleesbaar/ongeldig blokkeert nieuwe beoordeling/planning zonder bruikbare revisie; verwijzing Databronnen. Geaccepteerde revisie leidend tot expliciete activering; geen stille herlezing. Opgeslagen snapshot hervatbaar; oudere planning zonder revisie niet stil herclassificeren. Ingebouwde classificatie alleen historische regressies. Assistenttrainer Sen. persoonlijke en gezinsvrijstelling.
- Geb. dat. aanvullende geboortedatumalias naast Geb.dat. en Geboortedatum; eerste gevulde waarde, Geb.dat. vooraan.

## Technische verificatie

Geaccepteerde codecommit 2d5376d7c223a89e2eac2634d5397debbfc24034. CI #476 onafhankelijk groen geverifieerd: https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/48106781794. Codex rapporteert 1796 volledige en 154 gerichte tests. Twee live Sportlink-stappen overgeslagen.

| Ronde | Tests | CI | Commit (gerapporteerd) |
|---|---:|---:|---|
| E9B | 1719 | 468 | d67dec412f7d0d6ac12eddcc7407fe1874d6c849 |
| E9C | 1725 | 470 | d755d080cf478970965c827aa80e1085ccc16142 |
| E9D-01 | 1728 | 471 | dc326b05b46dfc1b9d9d6c102506ff50e922b08f |
| E9E-C1 | 1730 | 472 | b47574466d9f5a3dc41a985826f3854fcb273fad |
| O5 | 1766 | 473 | 20db012e97427cca3c44edd6c4795dbed4f3a650 |
| O6 | 1788 | 474 | 2a7c66af1bb579d362ff44fb16e4de19b3715410 |
| O7 | 1789 | 475 | c1a24fce8adb18a632ea5f874b99e45c1f6ff60b |
| O8 | 1796 | 476 | 2d5376d7c223a89e2eac2634d5397debbfc24034 |

## Lokale acceptatie

E8 voorwaardelijk geaccepteerd 29 november; E9A besluitvorming, E9B functioneel, E9C visueel, E9D regressie afgerond. E9E.1 omgeving, .2 presentatie, .3 capaciteit, .4 databronnen/configuratie, .5 nieuwe planning, .6 reguliere taakuitvoering, .7 beoordelen/corrigeren, .8 hervatten/navigatie/periode, .9 taakplichtconsistentie en .10 eindacceptatie alle geslaagd.

O4: dinsdag/vrijdag-afwijkingen zichtbaar en geblokkeerd; catalogus gecorrigeerd en geactiveerd, nieuwe planning 7–13 december: 25 diensten, capaciteit 62. O6: drie eerder onterecht voorgestelde O23-1-spelers bij overlap op 8 december niet meer voorgesteld; wedstrijd zichtbaar. O8: na expliciet toegestane reset van lokale testdatabase rechtstreeks Taakplichtcontrole geopend; drie specifieke situaties correct vrijgesteld, revisie zichtbaar; nieuwe planning 14–20 december normaal. Peildatum 15 december: 3146 personen, 659 in populatie, 2486 buiten, 1 selectieprobleem, 659 beoordeeld, 635 overeenkomsten, 24 afwijkingen, 0 onbetrouwbaar. Eerdere 632/24/3 op andere peildatum is geen gecontroleerde voor/na-proef.

E9E.10: revisie/catalogus, terugkeer planning, tijdelijke indelingen, volledige werkvoorraad, individuele correctie en KPI, herstart/hervatten, normale taakuitvoering alle geslaagd. Opdrachtgever: “E9E.10: alle zeven controlepunten zijn geslaagd. Akkoord met de integrale functionele acceptatie van Iteratie 11.”

Bewijsgrenzen: exacte populatiegelijkheid technisch getest, niet rechtstreeks UI; ambigue exportset lokaal tot bevestiging/annulering, daadwerkelijke publicatie technisch getest; ontbrekende/ongeldige classificatie en Planner-eerst technisch getest; niet alle lokale visuele bewijsbestanden onafhankelijk bekeken. Geen resterende functionele blokkade. Geen nieuwe integrale acceptatie nodig zolang code ongewijzigd.

## Vervolg

E9F documentatie, afzonderlijk merge-akkoord PR #74, integratieverificatie, afzonderlijke release naar main, consolidatie/opschoning, BL-13a haalbaarheid, BL-13b begeleide pilot, BL-13c beheerde productie. Consolidatie: read-only Codex-inventarisatie van branches, structuur, oude code, tests/fixtures, documentatie, lokale omgevingen en GitHub-inrichting; ChatGPT voorstel, expliciet CKC-besluit, uitsluitend goedgekeurde uitvoering, regressie en passende functionele verificatie, aparte GO/NO-GO. Geen opportunistische refactoring of ongeautoriseerde testverwijdering. RPA vereist aparte uitvoerbevestiging; terugdraaien na uitvoering via Sportlink.

Productieaandachtspunt: circa 2300 oude leden in export; onderzoek selectie en gevolgen voor historie, taakplicht, huishoudcontext en integriteit, geen huidige contractwijziging.

Geen echte exports, persoonsgegevens of authenticatiegegevens opnemen in GitHub.
