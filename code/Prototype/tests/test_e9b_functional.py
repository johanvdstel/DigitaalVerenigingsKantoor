"""E9B regression contracts with synthetic files, isolated storage and mocked APIs."""
from dataclasses import replace
from datetime import date, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

from dvk.export_set import destination_state, possible_assignments, publish_export_set, recover_export_set
from dvk.function_classification import FunctionClassifier, LEGACY_CLASSIFICATION_CSV
from dvk.local_csv_sources import LocalCsvSourceApplicationService
from dvk.planner_presenter import period_capacity
from dvk.planning_configuration import CATALOG_FILES, CLASSIFICATIONS, provision_classifications
from dvk.sportlink_exports import EXPORT_FILENAMES, ExportFileError
from test_candidate_context_v05 import context, exports, propose, service
from test_new_planning_9a2 import open_page, sources
from test_programma_team_linking_v05 import row
from test_volunteer_planning_integration_v05 import seed_work, snapshot


@pytest.fixture
def app_module():
    path = Path(__file__).parents[1] / "streamlit_app.py"
    spec = spec_from_file_location("e9b_test_streamlit_app", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def api_counts(calls):
    return tuple(sum(kind == target for kind, _ in calls) for target in ("program", "volunteers"))


def button_with(app, prefix):
    return next(button for button in app.button if (button.key or "").startswith(prefix))


def test_planner_and_explicit_refresh_call_boundaries(sources, tmp_path, monkeypatch):
    _, calls = sources
    app, database = open_page(tmp_path)
    app.button(key="nav-planning").click().run()
    app.button(key="activate-planning").click().run()
    assert api_counts(calls) == (1, 4)
    calls.clear()
    from dvk import shift_catalog
    original = shift_catalog.load_shift_catalog

    def record_catalog(*args, **kwargs):
        calls.append(("config", None))
        return original(*args, **kwargs)

    monkeypatch.setattr(shift_catalog, "load_shift_catalog", record_catalog)
    app.checkbox(key="planner-free-only").check().run()
    button_with(app, "planner-duty-").click().run()
    button_with(app, "candidate-detail-").click().run()
    next(check for check in app.checkbox if check.key.startswith("candidate-pick-")).check().run()
    app.button(key="planner-assign").click().run()
    assert len(snapshot(database)[1]) == 1
    app.button(key="planner-review").click().run()
    button_with(app, "planner-undo-").click().run()
    assert not snapshot(database)[1]
    app.button(key="nav-sources").click().run()
    app.button(key="nav-planning").click().run()
    fresh, _ = open_page(tmp_path)
    fresh.button(key="nav-planning").click().run()
    fresh.button(key="resume-planning").click().run()
    assert calls == []
    fresh.button(key="nav-sources").click().run()
    fresh.button(key="load-candidate-sources").click().run()
    assert api_counts(calls) == (1, 0)
    from dvk.historical_backlog import HISTORICAL_FILENAME
    assert [name for kind, name in calls if kind == "csv"] == [*EXPORT_FILENAMES.values(), HISTORICAL_FILENAME]
    calls.clear()
    sync = button_with(fresh, "sync-volunteers-")
    assert sync.disabled
    fresh.checkbox(key=f"confirm-source-{sync.key}").check().run()
    fresh.checkbox(key=f"confirm-source-{sync.key}").uncheck().run()
    assert sync.key == button_with(fresh, "sync-volunteers-").key
    assert button_with(fresh, "sync-volunteers-").disabled and calls == []
    fresh.checkbox(key=f"confirm-source-{sync.key}").check().run()
    fresh.button(key=sync.key).click().run()
    assert api_counts(calls) == (0, 4)
    assert [name for kind, name in calls if kind == "csv"] == ["Leden.csv"]
    calls.clear()
    fresh.button(key="nav-planning").click().run()
    fresh.button(key="start-new-planning").click().run()
    widget = fresh.date_input(key="planning-from")
    widget.set_value(widget.value + timedelta(days=7)).run()
    fresh.button(key="activate-planning").click().run()
    assert calls == []
    fresh.button(key="confirm-close-planning").click().run()
    assert api_counts(calls) == (1, 4)


@pytest.mark.parametrize("kind", ["catalog", "classifications"])
def test_configuration_cancel_stale_validation_and_restart(sources, tmp_path, kind):
    folder, calls = sources
    (folder / CLASSIFICATIONS).unlink()
    provision_classifications(folder)
    with pytest.raises(FileExistsError):
        provision_classifications(folder)
    path = folder / (CATALOG_FILES[0] if kind == "catalog" else CLASSIFICATIONS)
    valid = path.read_bytes()
    app, database = open_page(tmp_path)
    app.button(key="nav-planning").click().run()
    app.button(key="activate-planning").click().run()
    with database.unit_of_work() as uow:
        old = uow.planning_sessions.get()
    seed_work(database, old.catalog.bindings(old.period)[0].service)
    previous = snapshot(database)
    calls.clear()
    app.button(key="nav-sources").click().run()
    app.button(key=f"reload-{kind}").click().run()
    app.button(key=f"cancel-reload-{kind}").click().run()
    path.write_bytes(b"ongeldig")
    app.button(key=f"reload-{kind}").click().run()
    assert app.error and not any(button.key == f"confirm-reload-{kind}" for button in app.button)
    path.write_bytes(valid)
    app.button(key=f"reload-{kind}").click().run()
    path.write_bytes(valid + b"\n")
    app.button(key=f"confirm-reload-{kind}").click().run()
    assert app.error and calls == [] and snapshot(database) == previous
    app.button(key=f"reload-{kind}").click().run()
    app.button(key=f"confirm-reload-{kind}").click().run()
    assert calls == [] and snapshot(database) == ((), (), None)
    subprocess.run([sys.executable, "-B", "-c", """
import sys
from dvk.persistence import SQLiteDatabase
with SQLiteDatabase(sys.argv[1]).unit_of_work(migrate_schema=False) as work:
    assert work.planning_sessions.get() is None
    assert work.planning_sessions.configuration(sys.argv[2]).digest
    assert not work.temporary_planning.all()
""", str(database.path), kind], check=True, timeout=30)
    fresh, _ = open_page(tmp_path)
    fresh.button(key="nav-planning").click().run()
    assert not any(button.key == "resume-planning" for button in fresh.button)
    assert calls == []
    path.write_bytes(b"ongeldig")
    fresh.button(key="activate-planning").click().run()
    assert api_counts(calls) == (1, 4)
    with database.unit_of_work() as uow:
        session = uow.planning_sessions.get()
        accepted = uow.planning_sessions.configuration(kind)
        if kind == "classifications":
            candidate = uow.planning_sessions.candidate_sources(session.session_id).context
            assert candidate.source.classification_csv == accepted.classification_csv
        else:
            assert session.catalog == accepted.catalog


def test_export_publication_cancellation_failure_and_restart(sources, monkeypatch):
    folder, calls = sources
    files = exports(functions=[{"Rel. code": "M1", "Functie": "Assistenttrainer Sen."}])
    uploads = tuple((f"willekeurig-{index}.csv", data) for index, data in enumerate(files.values()))
    choices, _ = possible_assignments(uploads)
    assert choices == (tuple(files),)
    assert not possible_assignments(uploads[:-1])[0]
    with pytest.raises(ExportFileError, match="identieke inhoud"):
        possible_assignments(uploads[:-1] + uploads[:1])

    stale = destination_state(folder)
    # A missing original target must be removed again after an interrupted publication.
    (folder / "Leden.csv").unlink()
    before = destination_state(folder)
    with pytest.raises(ExportFileError, match="doelbestanden zijn gewijzigd"):
        publish_export_set(folder, files, confirmed=True, expected_state=stale)
    with pytest.raises(ExportFileError, match="Bevestig"):
        publish_export_set(folder, files, confirmed=False, expected_state=before)
    assert destination_state(folder) == before
    from dvk import export_set
    original_replace = export_set._replace

    for exception in (OSError("synthetic disk failure"), KeyboardInterrupt()):
        def fail_third(path, target):
            if path.name == "new-2":
                with pytest.raises(ExportFileError):
                    LocalCsvSourceApplicationService().load()
                raise exception
            return original_replace(path, target)

        with monkeypatch.context() as patch:
            patch.setattr(export_set, "_replace", fail_third)
            expected = ExportFileError if isinstance(exception, OSError) else KeyboardInterrupt
            with pytest.raises(expected):
                publish_export_set(folder, files, confirmed=True, expected_state=before)
        if isinstance(exception, KeyboardInterrupt):
            with pytest.raises(ExportFileError, match="Herstel"):
                LocalCsvSourceApplicationService().load()
            recover_export_set(folder)
        assert destination_state(folder) == before
        assert not (folder / "Leden.csv").exists()
        assert calls == []

    publish_export_set(folder, files, confirmed=True, expected_state=before)
    assert {dataset: (folder / filename).read_bytes() for dataset, filename in EXPORT_FILENAMES.items()} == files
    assert calls == []


@pytest.mark.parametrize("today, monday", [
    (date(2026, 11, 29), date(2026, 11, 30)),
    (date(2026, 11, 30), date(2026, 12, 7)),
    (date(2026, 12, 31), date(2027, 1, 4)),
])
def test_next_calendar_week(today, monday, app_module):
    assert app_module._default_planning_date(today, "Week") == monday
    assert app_module._default_planning_date(today, "Dag") == today
    assert app_module._default_planning_date(today, "Periode") == today


def test_graphical_capacity_is_capped_per_service():
    def service(maximum, sl, dvk):
        return SimpleNamespace(maximum_staff=maximum, source_occupancy=sl, temporary_occupancy=dvk,
                               remaining_capacity=max(0, maximum - sl - dvk))
    rows = [service(39, 40, 1), service(25, 0, 0), service(0, 0, 2)]
    view = period_capacity(rows, True)
    assert (view.maximum, view.sportlink, view.temporary, view.free) == (64, 40, 3, 25)
    assert view.graphical == (39, 0, 25) and view.graphical_percentages == (61, 0, 39)
    assert period_capacity([service(2, 1, 3)], True).graphical == (1, 1, 0)
    assert period_capacity([rows[-1]], True).graphical_percentages is None
    assert period_capacity(rows, False).graphical is None


def test_birth_date_alias_and_conflict_precedence():
    data = exports()
    original = data["leden"]
    data["leden"] = original.replace(b"Geb.dat.", b"Geb. dat.")
    assert context(data).source.persons[0].birth_date == date(1990, 1, 1)
    data["leden"] = original.replace(b"Geb.dat.", b"Geb.dat.;Geboortedatum;Geb. dat.")
    data["leden"] = data["leden"].replace(b"01-01-1990;", b"01-01-1990;01-01-2000;01-01-2010;")
    assert context(data).source.persons[0].birth_date == date(1990, 1, 1)
    data["leden"] = data["leden"].replace(b"01-01-1990;", b";")
    assert context(data).source.persons[0].birth_date == date(2000, 1, 1)


def test_assistant_trainer_is_exempt_but_positive_sportlink_a_remains_authoritative(tmp_path):
    provision_classifications(tmp_path)
    rules = (tmp_path / CLASSIFICATIONS).read_text()
    assert FunctionClassifier.from_text(rules)
    data = exports(functions=[{"Rel. code": "M1", "Functie": "Assistenttrainer Sen."}])
    old = context(data)
    assert old.source.classification_csv == LEGACY_CLASSIFICATION_CSV
    new = replace(old, source=replace(old.source, classification_csv=rules))
    rights = new.source.function_classification.persons[0]
    assert rights.self_exempt and rights.household_exempt
    result = propose(new)
    assert result.controls[0].expectation.expected_required_hours == 0
    assert result.controls[0].status == "afwijking"
    assert result.planned[0].proposal.A == 10


def test_o1_notices_use_duty_population_but_keep_source_rows():
    data = exports(members=[dict(pid="M1", born="", team="O17-1", number="1"),
                            dict(pid="M2", born="", team="O17-1", number="2")])
    data["leden"] = data["leden"].replace(b"M2;Synthetisch lid M2;;Definitief;", b"M2;Synthetisch lid M2;;Aspirant lid;")
    result = propose(context(data))
    assert {item.person_id for item in result.controls} == {"M1", "M2"}
    assert [item.person_id for item in result.notice_controls] == ["M1"]


@pytest.mark.parametrize("raw, expected", [
    ([], "Geen wedstrijden ontvangen van Sportlink."),
    ([row(status="Afgelast")], "Geen operationele wedstrijden ontvangen."),
    ([row("CKC O99-9", wedstrijddatum="2026-10-24T11:00:00+02:00")], "Geen bruikbare wedstrijden in deze periode. Wedstrijden zijn overgeslagen wegens teamkoppeling."),
    ([row()], "Geen bruikbare wedstrijden in deze periode."),
    (None, "Wedstrijdcontext onbekend. Bekijk de bronstatus."),
])
def test_o2_empty_match_messages(monkeypatch, raw, expected, app_module):
    streamlit = Mock()
    monkeypatch.setattr(app_module, "st", streamlit)
    app_module._render_dashboard_fixtures((), context(rows=raw) if raw is not None else None, None, None, None)
    streamlit.info.assert_called_once_with(expected)



def test_o2_no_usable_match_on_selected_day_keeps_full_program(monkeypatch, app_module):
    streamlit = Mock()
    monkeypatch.setattr(app_module, "st", streamlit)
    source = context(rows=[row()])
    streamlit.expander.return_value = MagicMock()
    app_module._render_dashboard_fixtures(source.program.matches, source, service(), None, None)
    streamlit.caption.assert_any_call("Geen bruikbare wedstrijden op de dag van de geselecteerde dienst.")
    streamlit.expander.assert_called_once_with("Volledig programma · 1 wedstrijden")


def test_upload_ui_preserves_active_planning_and_requires_confirmation(sources, tmp_path):
    folder, calls = sources
    app, database = open_page(tmp_path)
    app.button(key="nav-planning").click().run()
    app.button(key="activate-planning").click().run()
    with database.unit_of_work() as uow:
        session = uow.planning_sessions.get()
        candidates = uow.planning_sessions.candidate_sources(session.session_id)
    seed_work(database, session.catalog.bindings(session.period)[0].service)
    before = snapshot(database)
    original = destination_state(folder)
    calls.clear()
    app.button(key="nav-sources").click().run()
    files = exports(members=[dict(pid="M1", born="ongeldig", team="O17-1")])
    uploader = next(widget for widget in app.get("file_uploader") if widget.key == "export-set-upload")
    uploader.set_value([(f"upload-{index}.csv", data, "text/csv")
                        for index, data in enumerate(files.values())]).run()
    app.button(key="prepare-export-set").click().run()
    assert any("Inhoudelijke bronmeldingen" in note.value for note in app.warning)
    app.button(key="cancel-export-set").click().run()
    assert destination_state(folder) == original and calls == []
    app.button(key="prepare-export-set").click().run()
    app.button(key="confirm-export-set").click().run()
    assert not app.exception and calls == []
    assert snapshot(database) == before
    with database.unit_of_work() as uow:
        assert uow.planning_sessions.get() == session
        assert uow.planning_sessions.candidate_sources(session.session_id) == candidates
    assert {dataset: (folder / filename).read_bytes() for dataset, filename in EXPORT_FILENAMES.items()} == files


def test_export_durable_commit_marker_keeps_the_new_set_on_restart(sources, monkeypatch):
    from dvk import export_set
    folder, calls = sources
    files = exports()
    before = destination_state(folder)

    def interrupt(*args):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(export_set, "_finish", interrupt)
        with pytest.raises(KeyboardInterrupt):
            publish_export_set(folder, files, confirmed=True, expected_state=before)
    with pytest.raises(ExportFileError, match="Herstel"):
        LocalCsvSourceApplicationService().load()
    recover_export_set(folder)
    assert {dataset: (folder / filename).read_bytes() for dataset, filename in EXPORT_FILENAMES.items()} == files
    assert calls == []
