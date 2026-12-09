# DVK v0.5.0 — consolidatieverslag

**Verificatie op 9 december 2026. Eindadvies: GO voor formele afsluiting van de consolidatie.** Het advies geldt voor de geverifieerde Mac-ontwikkelomgeving en de behouden prototype-release. De Windows-pilot heeft eigen acceptatievoorwaarden.

## GitHub en release

Bij de eindcontrole was `main` de enige GitHub-branch en stonden er geen PR’s open. De geverifieerde consolidatiecommit is `f2e425f990a28a0ff286c4ac2e955523b318fe3a`. [PR #75](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/75) en [PR #76](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/76) zijn gemerged. [PR #15](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/15) en [PR #26](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/pull/26) zijn zonder merge gesloten met verwijzingen naar de geldende contracten. De repository blijft openbaar en verwijdert gemergede werkbranches automatisch.

Tag [v0.5.0](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/releases/tag/v0.5.0) verwijst ongewijzigd naar `e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f`. Sinds de release zijn documentatie, Git-ignorepatronen en CI-indeling gewijzigd en vier ongebruikte importdoorverwijzingen verwijderd. De geaccepteerde functionaliteit en broncontracten blijven leidend.

## Afgeronde werkzaamheden

- **Werkpakket 1:** release- en projectstatus, functioneel contract, broncontracten en CKC-beleidsregelindex geactualiseerd. De plannerhandleiding volgt de werkvolgorde. Historische stukken zijn op hun oorspronkelijke locatie via de [historische index](historische-documentatie.md) bereikbaar. Git-ignorepatronen dekken onder meer SQLite-nevenbestanden en lokale configuratie af. De gerichte historiecontrole vond binnen haar afgesproken patroonbereik geen treffers. De 74 historische GitHub-branches zijn na akkoord verwijderd.
- **Werkpakket 2:** vier ongebruikte importdoorverwijzingen verwijderd. De complete pytest-suite draait eenmaal per CI-run, met een JUnit-rapport. De historische acceptatierunners en alle testgevallen zijn behouden. De negen goedgekeurde lokale mappen zijn na borging verwijderd. De actieve ontwikkelcheckout, release-referentie, bestaande Python-omgeving en externe datamap hebben elk een eigen rol.

## Integrale eindcontrole

| Controle | Resultaat |
|---|---|
| Regressies | De volledige synthetische suite op de geverifieerde commit gaf **1.796 geslaagde tests**. [CI #502](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/48399131952) rapporteerde hetzelfde aantal. Beide live Sportlink-proeven in CI waren overgeslagen. |
| Basiswerking | Een geïsoleerde AppTest-proef op dezelfde code doorliep een nieuwe planning, dienst- en kandidaatweergave, Planning beoordelen, Databronnen, Taakplichtcontrole en No-showmanagement. Bij de start waren er één gemockte Programma-aanroep en vier gemockte Vrijwilligers-aanroepen. Daarna volgden nul aanroepen. Het testproces blokkeerde extern netwerkverkeer. Er zijn geen Sportlink-schrijfacties gedaan. |
| Documentatie | Relatieve Markdown-bestandslinks en ondersteunde kopankers zijn statisch gecontroleerd. De [actuele ingang](../README.md), geldende contracten, gebruikershandleiding en historische bewijsstukken zijn afzonderlijk vindbaar. |
| Ontwikkeling | `~/Development/DVK` is schoon en staat op de geverifieerde main-commit. De startproef met `~/Development/DVK-venv` op localhost:8766 slaagde. De ontwikkelproef is daarna gestopt. |
| Release | `~/Development/DVK-v0.5.0` bleef op de oorspronkelijke releasecommit en bereikbaar op localhost:8765. |
| Bronnen en back-up | `~/Development/DVK-Data` bevat de vijf reguliere exports. De externe catalogus en functieclassificatie zijn gevalideerd en de bestaande lokale Sportlink-instelling is leesbaar. De databaseback-up van de voormalige acceptatieomgeving is aanwezig en slaagde opnieuw voor de SQLite-integriteitscontrole. |
| Afhankelijkheden | De gecontroleerde runtime- en CI-paden verwijzen niet naar de verwijderde acceptatiecheckout of de voormalige integratiebranch. De ontwikkelstart en de releasecontrole slaagden na de opschoning. |

## Overdracht

| Onderwerp | Bestemming |
|---|---|
| Windows-compatibiliteit | Vóór de [Windows-pilot](windows-installatie-pilot.md) oplossen en op de pilotcomputer verifiëren. De toepassing gebruikt `fcntl` en `os.O_DIRECTORY`, waardoor standaard Windows-Python nu niet kan starten. De uitvoeromgeving en een eventuele vervangende vergrendeling zijn open keuzes. |
| `~/Development/DVK-Iteratie2` | Voorlopig behouden. De bewaarbehoefte van de eigen database is nog niet vastgesteld. |
| C3C- en WP1-auditkopieën | Voorlopig behouden vanwege historische referenties. |
| Hosting, IAM, beveiliging en beheer | Blijven in de [productieroadmap](../PRODUCTIE-ROADMAP.md). Antwoorden op de hostinguitvraag zijn input voor een later architectuurbesluit. |
| RPA | Na de Windows-pilot, vanaf BL-13a en met afzonderlijke besluitvorming. Menselijke goedkeuring en aparte uitvoerbevestiging blijven vereist. |

De Mac-start, regressies, bronconfiguratie, gegevensborging en GitHub-eindstatus zijn aantoonbaar in orde. De open punten hebben een eigen vervolg en blokkeren de formele afsluiting van de consolidatie niet.
