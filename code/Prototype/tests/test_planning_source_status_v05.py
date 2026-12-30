"""BL-24 source evidence and synthetic UI regression."""
from dataclasses import replace
from datetime import datetime

from dvk.function_classification import LEGACY_CLASSIFICATION_CSV
from dvk.candidate_context import CandidateContextApplicationService
from dvk.historical_backlog import HISTORICAL_FILENAME, unavailable_history
from dvk.local_csv_sources import LocalCsvSourceApplicationService
from dvk.planning_source_presenter import planning_source_rows
from dvk.sportlink_exports import EXPORT_FILENAMES, default_export_directory
from test_candidate_context_v05 import context, exports, IDENTITY, PERIOD, factory
from test_candidate_context_ui_v05 import operational_page

MOMENT = datetime.fromisoformat('2026-10-20T12:34:00+02:00')
TIME = 'Laatst ingelezen door DVK'


def indexed(**kwargs):
    return {r['Databron']: r for r in planning_source_rows(**kwargs)}


def test_eight_sources_even_before_loading_and_no_invented_time():
    rows = indexed()
    assert list(rows) == [*EXPORT_FILENAMES.values(), HISTORICAL_FILENAME,
                          'Sportlink Vrijwilligers', 'Sportlink Programma']
    assert all(r[TIME] == 'Onbekend' for r in rows.values())
    assert all(r['Status'] in {'Niet geladen', 'Niet opgehaald'} for r in rows.values())


def test_known_csv_time_and_optional_history_are_independent():
    ctx = context()
    history = replace(unavailable_history('Historische bron ontbreekt.'), loaded_at=None)
    rows = indexed(context=replace(ctx, csv_loaded_at=MOMENT, historical_backlog=history))
    for filename in EXPORT_FILENAMES.values():
        assert rows[filename][TIME] == '20-10-2026 12:34'
        expected = 'Ingelezen, geen regels' if filename in ('Functies.csv', 'Commissies.csv') else 'Ingelezen'
        assert rows[filename]['Status'] == expected
    assert rows[HISTORICAL_FILENAME]['Type'] == 'CSV'
    assert rows[HISTORICAL_FILENAME][TIME] == 'Onbekend'
    assert 'planning blijft bruikbaar' in rows[HISTORICAL_FILENAME]['Bruikbaarheid']
    assert rows['Sportlink Programma']['Status'] == 'Geslaagd, geen operationele wedstrijden'
    assert 'geen operationele wedstrijden' in rows['Sportlink Programma']['Toelichting']


def test_provided_exports_have_unknown_import_time_and_no_age_warning():
    rows = indexed(context=context())
    assert rows['Leden.csv'][TIME] == 'Onbekend'
    old = replace(context(), csv_loaded_at=datetime.fromisoformat('2000-01-01T12:00:00+01:00'))
    for name in ('Functies.csv', 'Commissies.csv'):
        row = indexed(context=old)[name]
        assert row[TIME] == '01-01-2000 12:00'
        assert row['Bruikbaarheid'] == 'Beschikbaar'
        assert row['Toelichting'] == ''


def test_missing_regular_source_never_claims_other_files_available():
    (default_export_directory() / 'Teams.csv').unlink()
    from dvk.candidate_context import CandidateSourceError
    import pytest
    with pytest.raises(CandidateSourceError) as error:
        CandidateContextApplicationService(IDENTITY).load(
            classification_csv=LEGACY_CLASSIFICATION_CSV,
            period=PERIOD, source_period='2026-2027', client_id='synthetic', client_factory=factory(b'[]'))
    rows = indexed(load_error=str(error.value))
    assert rows['Teams.csv']['Status'] == 'Niet beschikbaar'
    assert "'Teams.csv' ontbreekt" in rows['Teams.csv']['Toelichting']
    assert all(rows[n]['Bruikbaarheid'] == 'Onbekend' for n in EXPORT_FILENAMES.values())


def test_local_load_metadata_preserved(monkeypatch):
    from dvk.local_csv_sources import LoadedLocalExports
    monkeypatch.setattr(LocalCsvSourceApplicationService, 'load',
                        lambda self: LoadedLocalExports(exports(), MOMENT, tuple(EXPORT_FILENAMES.values())))
    ctx = CandidateContextApplicationService(IDENTITY).load(
        classification_csv=LEGACY_CLASSIFICATION_CSV,
        period=PERIOD, source_period='2026-2027', client_id='synthetic', client_factory=factory(b'[]'))
    assert ctx.csv_loaded_at == MOMENT


def test_history_read_time_known_even_if_structure_invalid(monkeypatch):
    monkeypatch.setattr('dvk.local_csv_sources.read_export_text', lambda *a: 'invalid\n')
    history = LocalCsvSourceApplicationService().historical_backlog(person_ids=())
    assert not history.available
    assert history.loaded_at is not None
    rows = indexed(context=replace(context(), historical_backlog=history))
    assert rows[HISTORICAL_FILENAME][TIME] != 'Onbekend'
    assert rows[HISTORICAL_FILENAME]['Status'] == 'Niet beschikbaar / onbruikbaar'


def test_program_transport_failure_and_semantic_failure_are_distinct():
    ctx = context()
    failed = indexed(context=replace(ctx, program=None, error='Programma API niet beschikbaar'))['Sportlink Programma']
    assert failed['Status'] == 'Aanvraag mislukt'
    assert failed[TIME] == 'Onbekend'
    invalid = indexed(context=replace(ctx, error='Teamkoppeling onbekend'))['Sportlink Programma']
    assert invalid['Status'] == 'Technisch geslaagd'
    assert invalid['Bruikbaarheid'].startswith('Niet bruikbaar')
    assert 'Teamkoppeling onbekend' in invalid['Toelichting']


def test_volunteer_failure_preserves_last_success_time_and_usability():
    success = dict(start='2026-10-19', end='2026-10-25', fetched_at=MOMENT.isoformat(), identity={'total': 0})
    row = indexed(volunteer_success=success, volunteer_matching=True)['Sportlink Vrijwilligers']
    assert row['Status'] == 'Geslaagd, geen inroosteringen'
    assert 'inroosteringen: 0' in row['Toelichting']
    row = indexed(volunteer_success=success, volunteer_matching=True,
                  volunteer_attempt={'status': 'Mislukt', 'message': 'Synthetische netwerkfout'})['Sportlink Vrijwilligers']
    assert row['Status'] == 'Laatste verversing mislukt'
    assert row[TIME] == '20-10-2026 12:34'
    assert row['Bruikbaarheid'] == 'Gevalideerd voor gekozen periode'
    assert 'Vorige bron behouden' in row['Toelichting']


def test_ui_shows_complete_table_and_refresh_preserves_planning(operational_page):
    app, _, observed = operational_page
    app.button(key="nav-sources").click().run()
    import json
    csv_rows, api_rows, history_rows = (table.value for table in app.dataframe)
    columns = json.loads(app.dataframe[0].proto.columns)
    assert columns["Databron"]["pinned"] and columns[TIME]["width"] == 150
    assert columns["Toelichting"]["hidden"]
    notes = [t.value for panel in app.expander if panel.label == "Toelichting per bron" for t in panel.text]
    for table in (csv_rows, api_rows, history_rows):
        for row in table.to_dict("records"):
            if row["Toelichting"]:
                assert f"{row['Databron']} · {row['Toelichting']}" in notes
    assert csv_rows.Databron.tolist() + history_rows.Databron.tolist() + api_rows.Databron.tolist() == list(indexed())
    assert api_rows.columns.tolist() == [
        'Databron', 'Type', TIME, 'Status', 'Bruikbaarheid', 'Toelichting']
    historical_row = history_rows.set_index('Databron').loc[HISTORICAL_FILENAME]
    assert historical_row['Type'] == 'CSV'
    assert historical_row['Verplicht'] == 'Nee'
    assert historical_row['Beschikbaarheid'] == 'Ontbreekt'
    assert len(observed) == 1
    assert not any(b.key == 'load-candidate-sources' for b in app.button)
    app.button(key='nav-planning').click().run()
    assert not app.exception
    assert len(observed) == 1
    assert 'selected_service_id' in app.session_state


def test_demo_never_presents_synthetic_metadata_as_live():
    assert all(r['Status'] == 'Demonstratie' and r[TIME] == 'Onbekend'
               for r in planning_source_rows(context=context(), demo=True))


def test_available_history_time_and_partial_warnings_are_preserved():
    from dvk.historical_backlog import HistoricalBacklogSource
    from dvk.real_data_import import DataQualitySignal
    signal = DataQualitySignal('SYNTHETIC', 'WARNING', 'historical_duty', 'M1', 'Synthetische bronafwijking')
    history = HistoricalBacklogSource(True, signals=(signal,), message='Planner borgt vorig seizoen.', loaded_at=MOMENT)
    row = indexed(context=replace(context(), historical_backlog=history))[HISTORICAL_FILENAME]
    assert row[TIME] == '20-10-2026 12:34'
    assert row['Type'] == 'CSV'
    assert row['Status'] == 'Ingelezen'
    assert row['Bruikbaarheid'] == 'Deels bruikbaar; zie bronmeldingen'
    assert row['Toelichting'] == history.message


def test_regular_source_warnings_do_not_claim_whole_source_unusable():
    from dvk.real_data_import import DataQualitySignal
    ctx = context()
    signal = DataQualitySignal('SYNTHETIC', 'WARNING', 'functies', 'M1', 'Synthetische functie onbekend')
    ctx = replace(ctx, source=replace(ctx.source, signals=(signal,)))
    row = indexed(context=ctx)['Functies.csv']
    assert row['Status'] == 'Ingelezen'
    assert row['Bruikbaarheid'] == 'Bronmeldingen; zie datakwaliteit'
    assert row['Toelichting'] == signal.message


def test_csv_and_api_times_share_one_exact_label_and_keep_original_values():
    ctx = replace(context(), csv_loaded_at=MOMENT, fetched_at=MOMENT)
    success = dict(start='2026-10-19', end='2026-10-25', fetched_at=MOMENT.isoformat())
    rows = indexed(context=ctx, volunteer_success=success)
    assert len(rows) == 8
    assert all(list(r) == ['Databron', 'Type', TIME, 'Status', 'Bruikbaarheid', 'Toelichting']
               for r in rows.values())
    for name in EXPORT_FILENAMES.values():
        assert rows[name][TIME] == '20-10-2026 12:34'
    for name in ('Sportlink Programma', 'Sportlink Vrijwilligers'):
        assert rows[name][TIME] == '20-10-2026 12:34'
        assert 'begin van de DVK-' in rows[name]['Toelichting']
        assert 'actualisatie in Sportlink' in rows[name]['Toelichting']
    assert all(r[TIME] == 'Onbekend' for r in indexed().values())


def test_failed_volunteer_first_attempt_has_unknown_success_time():
    row = indexed(volunteer_attempt={'status': 'Mislukt', 'message': 'Synthetisch'})['Sportlink Vrijwilligers']
    assert row[TIME] == 'Onbekend'
    assert row['Status'] == 'Laatste verversing mislukt'
