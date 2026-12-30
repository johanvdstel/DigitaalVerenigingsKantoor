"""Shared Sportlink headers for local imports and explicit RPA selection."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ExportContract:
    required: tuple[str, ...]
    additional: tuple[str, ...]


BIRTH_DATE_COLUMNS = ("Geb.dat.", "Geboortedatum", "Geb. dat.")
CONTRACTS = {
    "leden": ExportContract(
        ("Rel. code", "Naam", "Lidstatus", "Status lidmaatschap", "Geb.dat.",
         "Afmelddatum", "Postcode", "Huisnummer", "Toevoeging", "Achternaam",
         "Voorletter(s)", "Tussenvoegsel(s)", "Roepnaam"),
        ("Lidsoort", "Straatnaam", "Plaats")),
    "functies": ExportContract(("Rel. code", "Functie"), ("Naam",)),
    "commissies": ExportContract(("Rel. code", "Commissie", "Functie"),
                                 ("Naam", "Begindatum", "Einddatum")),
    "teams": ExportContract(("Rel. code", "Team", "Teamrol", "Spelend lid", "Teamsoort", "Speeldag"),
                            ("Naam",)),
    "vrijwilligers_periode": ExportContract(
        ("Relatiecode", "Verplichte punten", "Gecorrigeerde punten",
         "Voldaan", "Nog ingedeeld", "Niet ingedeeld"), ("Volledige naam",)),
}


def required_columns(dataset):
    return CONTRACTS[dataset].required


def rpa_columns(dataset):
    return required_columns(dataset) + CONTRACTS[dataset].additional


def missing_columns(dataset, headers, profile="manual"):
    if profile not in ("manual", "rpa"):
        raise ValueError("Onbekend validatieprofiel.")
    columns = rpa_columns(dataset) if profile == "rpa" else required_columns(dataset)
    available = set(headers)
    if dataset == "leden" and available.intersection(BIRTH_DATE_COLUMNS):
        available.add(BIRTH_DATE_COLUMNS[0])
    return set(columns) - available
