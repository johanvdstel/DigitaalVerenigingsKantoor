"""A4.4.2 contract boundaries using only synthetic rows."""
from datetime import date

import pytest

from dvk.duty_control_presenter import validate_export_bytes
from dvk.export_contracts import missing_columns, required_columns, rpa_columns
from dvk.export_set import destination_state, publish_export_set, validate_export_set
from dvk.function_classification import LEGACY_CLASSIFICATION_CSV
from dvk.local_csv_sources import LocalCsvSourceApplicationService
from dvk.source_diagnostics import source_diagnostics
from dvk.sportlink_exports import EXPORT_FILENAMES
from test_candidate_context_v05 import context, csv_bytes, propose
from test_candidate_person_issues_v05 import data_with_two, ids, rows, write_rows

EXPECTED = {
    "leden": ("Rel. code;Naam;Lidstatus;Status lidmaatschap;Geb.dat.;Afmelddatum;Postcode;"
              "Huisnummer;Toevoeging;Achternaam;Voorletter(s);Tussenvoegsel(s);Roepnaam",
              "Lidsoort;Straatnaam;Plaats"),
    "functies": ("Rel. code;Functie", "Naam"),
    "commissies": ("Rel. code;Commissie;Functie", "Naam;Begindatum;Einddatum"),
    "teams": ("Rel. code;Team;Teamrol;Spelend lid;Teamsoort;Speeldag", "Naam"),
    "vrijwilligers_periode": ("Relatiecode;Verplichte punten;Gecorrigeerde punten;Voldaan;"
                              "Nog ingedeeld;Niet ingedeeld", "Volledige naam"),
}


def test_selection():
    assert EXPECTED.keys() == EXPORT_FILENAMES.keys()
    assert sum(len(required_columns(k)) for k in EXPECTED) == 30
    assert [len(rpa_columns(k)) for k in EXPECTED] == [16, 3, 6, 7, 7]
    for key, (base, additional) in EXPECTED.items():
        assert required_columns(key) == tuple(base.split(";"))
        assert rpa_columns(key) == tuple((base + ";" + additional).split(";"))


@pytest.mark.parametrize("key,field", [(k, f) for k in EXPECTED for f in rpa_columns(k)])
def test_each_header_and_empty_values(key, field):
    columns = ["Extra", *reversed(rpa_columns(key))]
    validate_export_bytes(csv_bytes(columns, [{}]), key, key, profile="rpa")
    columns.remove(field)
    data = csv_bytes(columns, [{}])
    assert missing_columns(key, columns, "rpa") == {field}
    with pytest.raises(ValueError, match="ontbrekende verplichte"):
        validate_export_bytes(data, key, key, profile="rpa")
    if field in required_columns(key):
        with pytest.raises(ValueError, match="ontbrekende verplichte"):
            validate_export_bytes(data, key, key)
    else:
        validate_export_bytes(data, key, key)


@pytest.mark.parametrize("alias", ["Geb.dat.", "Geb. dat.", "Geboortedatum"])
def test_profile_alias_and_order(alias):
    data = data_with_two()
    for key in data:
        fields = ["Extra", *reversed(rpa_columns(key))]
        records = rows(data, key)
        if key == "leden":
            fields[fields.index("Geb.dat.")] = alias
            for record in records:
                record[alias] = record.pop("Geb.dat.")
        data[key] = csv_bytes(fields, records)
    assert validate_export_set(data, "rpa").profile == "rpa"
    assert ids(propose(context(data))) == ["M1", "M2"]


@pytest.mark.parametrize("extra", ["", "different"])
def test_three_rows_rejected_but_other_member_assessable(extra):
    files = data_with_two()
    first, second = rows(files, "leden")
    write_rows(files, "leden", [first, second, second, {**second, "Extra": extra}])
    result = validate_export_set(files)
    assert result.record_counts["leden"] == 4 and result.signal_counts["leden"] == 1
    ctx = context(files)
    assert ids(propose(ctx)) == ["M1"]
    issues = [d for d in source_diagnostics(ctx.source) if d.code == "DUPLICATE_PERSON_SOURCE_RECORD"]
    assert [d.row_number for d in issues] == [2, 3, 4]
    assert all(d.person_id == "M2" for d in issues)


def test_duty_control_isolates_bad_dates_missing_ids_and_orphan_row_numbers():
    local = LocalCsvSourceApplicationService()
    files = data_with_two()
    for key in ("leden", "teams", "vrijwilligers_periode"):
        values = rows(files, key)
        values[0]["Relatiecode" if key == "vrijwilligers_periode" else "Rel. code"] = "1"
        if key == "leden":
            values[1]["Geb.dat."] = "invalid"
            values.append({**values[0], "Rel. code": ""})
        write_rows(files, key, values)
    files["functies"] = csv_bytes(required_columns("functies"), [{"Rel. code": "unknown"}])
    publish_export_set(local.directory, files, confirmed=True, expected_state=destination_state(local.directory))
    view = local.duty_control(as_of=date(2026, 10, 24), source_period="2026-2027",
                              classification_csv=LEGACY_CLASSIFICATION_CSV).dashboard
    assert [(r.person_id, r.status) for r in view.rows] == [("1", "overeenkomst")]
    assert {"INVALID_BIRTH_DATE", "MISSING_PERSON_ID", "UNMATCHED_PERSON_REFERENCE"} <= {
        s.code for s in view.source.signals}
    assert ids(propose(context(files))) == ["1"]
