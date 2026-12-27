# A3 · Historische acceptatie op 24 december 2026

Dit document is tijdens A4.4.1b achteraf samengesteld uit privacygecontroleerde technische waarnemingen, oorspronkelijke rapportages en latere verificaties. Het is geen origineel A3.7-eindrapport. De [A4-referentie](../../DVK-A4-ontwerp.md) legt de geaccepteerde status vast.

## Chronologie en herkomst

1. **A3.2b, afzonderlijke ledenproef.** Het lokale log `a32b.txt` (regel 19) bevestigt de zestien benodigde kolommen, de telling en het behoud van de oorspronkelijke bytes.
2. **Eerste succesvolle integrale reeks.** Na eerdere proefstappen registreerde `a3-eerste-run-14b78cf2.txt` de vijf geslaagde bestandscontroles op regels 227, 246, 265, 286 en 303. Regel 315 vermeldt 74,2 seconden.
3. **Oorspronkelijke A3.7-rapportage.** Het eindrapport in de oorspronkelijke Codex-chat beschreef die eerste reeks. De afzonderlijke koude start stond toen nog open. Er is geen afzonderlijk oorspronkelijk A3.7-rapportbestand aangetroffen.
4. **Aanvullende koude start op 24 december 2026.** De afzonderlijke chatrapportage en het oorspronkelijke log `a3.txt` documenteren de geslaagde eerste poging met één interactieve aanmelding en 73,4 seconden exporttijd. De waarnemingen staan hieronder.
5. **Overdrachtsinventarisatie.** Na acceptatie zijn de proefmodules, de W2-afhankelijkheid, de runtime en de eerste bekende codehashes vastgelegd.
6. **A4.4.1a.** De drie codehashes kwamen exact overeen met de overdrachtsinventarisatie. De lokaal aanwezige versies zijn gecontroleerd en de drie loghashes voor het eerst vastgesteld. Alleen de aanwezigheid van de laatste exportmap is gecontroleerd.

## Koude start · oorspronkelijke waarnemingen

De vastgelegde runtime bestond uit Python 3.13.15, Playwright 1.66.1, Greenlet 3.5.6 en Google Chrome 159.0.8154.58. In `a3.txt` vermelden regels 1–3 de browserversie, het bereiken van het dashboard na 168,9 seconden en de eerste poging.

| Export | Regels in a3.txt | Records | Unieke codes | Kolommen |
|---|---:|---:|---:|---:|
| Leden | 16–18 | 663 | 663 | 19 |
| Functies | 35–37 | 136 | 122 | 3 |
| Commissies | 54–56 | 145 | 92 | 6 |
| Teams | 75–77 | 463 | 428 | 7 |
| Overzicht per periode | 92–94 | 663 | 663 | 7 |

Alle vijf bestanden doorstonden de toenmalige structuurcontrole. Er waren geen lege codes. Regels 82–83 bevestigen het seizoen 2026/2027 van 1 juli 2026 tot en met 30 juni 2027. Regel 99 meldt voor de urenexport geen onbekende codes en geen leden zonder regel. Regels 105–108 bevestigen de exportduur van 73,4 seconden, de succesvolle afmelding en de sluiting van Chrome na in totaal 244,4 seconden.

Deze aantallen en doorlooptijden zijn historische waarnemingen. Ze gelden niet als toekomstige acceptatienormen.

## Lokale bewijsstukken · SHA-256 bij A4.4.1a

| Oorspronkelijk lokaal logboek | SHA-256 |
|---|---|
| `a32b.txt` | `6f13453a492234d625785edcb2abf5600de53908a7ebe3efcb32cd8e01ee8847` |
| `a3-eerste-run-14b78cf2.txt` | `3381ccb761d196e2756143ef67f94429d3c023542ab30b51a43f7cd72e5206cb` |
| `a3.txt` | `825fb1b69440e4d6cd7d6f388a852ee61187fcac3debb7d4aefbdabcb200bfac` |

De ruwe logs, exports en chatgeschiedenis blijven buiten het archief. Er zijn geen gelijktijdige codehashes van de acceptatierun en geen eerdere onafhankelijke loghashes bekend. Het [manifest](SHA256SUMS) identificeert de later gecontroleerde code. Tijdens A4.4.1 zijn de historische exports niet opnieuw inhoudelijk geverifieerd en is de proef niet opnieuw uitgevoerd.
