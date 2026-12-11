"""Generate a small, entirely fictional offline I3 source set."""
from pathlib import Path
import shutil
import sys


def make_sources(folder):
    folder.mkdir(mode=0o700)
    exports = {
        "Leden.csv": "Rel. code;Naam;Geb.dat.;Lidstatus;Lidsoort;Status lidmaatschap\n"
                     "SYNTH-I3;Synthetisch testlid;01-01-1980;Actief;Veld;Actief\n",
        "Functies.csv": "Rel. code;Functie\n",
        "Commissies.csv": "Rel. code;Commissie;Functie\n",
        "Teams.csv": "Rel. code;Team;Teamsoort;Teamrol;Spelend lid;Speeldag\n",
        "Overzicht per periode.csv": "Relatiecode;Verplichte punten;Gecorrigeerde punten;"
                                     "Voldaan;Nog ingedeeld;Niet ingedeeld\nSYNTH-I3;10;0;0;0;10\n",
    }
    for name, content in exports.items():
        (folder / name).write_text(content, encoding="utf-8")
    config = Path(__file__).resolve().parents[3] / "code/Prototype/dvk/configuration"
    for name in ("shift_definitions.csv", "shift_week_pattern.csv"):
        shutil.copyfile(config / name, folder / name)
    shutil.copyfile(config / "function_classification_template.csv", folder / "function_classification.csv")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Geef het pad naar een nieuwe synthetische bronmap op.")
    make_sources(Path(sys.argv[1]).expanduser().resolve())
