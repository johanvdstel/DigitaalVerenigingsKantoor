# W2 — Acceptatieverslag

Technisch geaccepteerd door Johan / CKC op 23 december 2026. Documentaire acceptatie en merge volgen afzonderlijk.

De acht W2-werkpakketten zijn samengevoegd tot één proportionele technische opdracht; geen afzonderlijke W2.4-ontwerppoort. W1 blijft historisch geldig.

- Baseline a45be2b45cc3f8b5fb10ea9e2b42c5855398181c; technische oplevercommit e49bddd83c6e25f842956530e598bf64b9f60da5; PR #80, 17 technische bestanden.
- [Windows-CI](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/51407615846): 1803 geslaagd, Python 3.13.17, Streamlit 1.68.0, x64, loopback-start en healthcheck geslaagd.
- [Ubuntu-CI](https://github.com/johanvdstel/DigitaalVerenigingsKantoor/actions/runs/51407615848): 1802 geslaagd.
- macOS lokaal volgens Codex: 1802 geslaagd, Python 3.11.16; eerdere wisselende time-outs, finale suite zonder gewijzigde tijdslimieten geslaagd. Niet onafhankelijk geverifieerd.

PR-head, bestandsomvang en beide CI-conclusies gecontroleerd; applicatiepatch en workflow beoordeeld, geen volledige testaudit. Volgens Codex alle 1796 oorspronkelijke regressies behouden. Windows-directoryhandles, MoveFileExW write-through, behoud POSIX-route, journal en herstel; profielisolatie, tijdelijke bestanden, ACL-diagnoseopslag, tzdata en aparte Windows-CI. Procesregressies omvatten concurrentie, procesbeëindiging, read-only mappen, aliassen/junctions, open bestanden en onderbreking voor/na commit. Geen live API, echte CKC-data, beleidswijziging, installer, RPA of wijziging aan release-tag of PR #78.

Windows Server 2025 CI is geen fysieke Windows 11 Home-proef. Werkelijke stroomuitval en aparte interactieve gebruikerssessies niet fysiek getest; Surface-prestaties, browser en schermindeling volgen bij praktijkgebruik. Aanvaardbaar voor prototype; geen synthetische testfase bij Dennis.

Ubuntu blijft bestaande CI, geen operationeel doelplatform. Na W2-merge eerst RPA-bronvernieuwing verder brengen en onder Windows verifiëren; daarna W3 voor de geïntegreerde runtime. Geen BL-13-writeback. W3 vereist afzonderlijke opdracht.
