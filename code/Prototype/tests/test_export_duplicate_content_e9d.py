"""E9D-01: an identical upload cannot supply another export source."""
import pytest

from dvk.export_set import destination_state, publish_export_set
from dvk.sportlink_exports import EXPORT_FILENAMES, EXPORT_TRANSACTION, ExportFileError
from test_candidate_context_v05 import csv_bytes, exports
from test_new_planning_9a2 import open_page, sources
from test_volunteer_planning_integration_v05 import seed_work, snapshot


def ambiguous_exports(*, duplicate=False):
    data = exports()
    fields = ["Rel. code", "Commissie", "Functie"]
    data["commissies"] = csv_bytes(fields, [{"Rel. code": "M1", "Commissie": "SYNTH", "Functie": "Lid"}])
    data["functies"] = data["commissies"] if duplicate else csv_bytes(fields, [])
    return data


def upload(app, data):
    widget = next(item for item in app.get("file_uploader") if item.key == "export-set-upload")
    widget.set_value([(f"upload-{dataset}.csv", payload, "text/csv")
                      for dataset, payload in data.items()]).run()


def target_bytes(folder):
    return {dataset: (folder / name).read_bytes() for dataset, name in EXPORT_FILENAMES.items()}


def test_duplicate_upload_rejected_before_assignment_without_changing_planning(sources, tmp_path, monkeypatch):
    monkeypatch.setattr("dvk.rpa_application.fallback_available", lambda: True)
    folder, calls = sources
    app, database = open_page(tmp_path)
    app.button(key="nav-planning").click().run()
    app.button(key="activate-planning").click().run()
    with database.unit_of_work() as uow:
        session = uow.planning_sessions.get()
        candidates = uow.planning_sessions.candidate_sources(session.session_id)
    seed_work(database, session.catalog.bindings(session.period)[0].service)
    before_planning = snapshot(database)
    before_files = target_bytes(folder)
    calls.clear()

    app.button(key="start-new-planning").click().run()
    upload(app, ambiguous_exports(duplicate=True))

    error = next(item.value for item in app.error if "identieke inhoud" in item.value)
    assert "upload-functies.csv" in error and "upload-commissies.csv" in error
    assert not any(item.label == "Kies de juiste brontoewijzing" for item in app.selectbox)
    assert not any(item.key in {"prepare-export-set", "confirm-export-set"} for item in app.button)
    assert not app.exception and not calls
    assert target_bytes(folder) == before_files and snapshot(database) == before_planning
    with database.unit_of_work() as uow:
        assert uow.planning_sessions.get() == session
        assert uow.planning_sessions.candidate_sources(session.session_id) == candidates


def test_direct_publish_rejects_duplicate_bytes_before_any_staging(sources):
    folder, calls = sources
    before_files = target_bytes(folder)
    with pytest.raises(ExportFileError, match=r"identieke inhoud.*Functies\.csv.*Commissies\.csv"):
        publish_export_set(folder, ambiguous_exports(duplicate=True), confirmed=True,
                           expected_state=destination_state(folder))
    assert target_bytes(folder) == before_files
    assert not (folder / EXPORT_TRANSACTION).exists()
    assert not calls


def test_distinct_ambiguous_uploads_can_be_assigned_and_published(sources, tmp_path, monkeypatch):
    monkeypatch.setattr("dvk.rpa_application.fallback_available", lambda: True)
    folder, calls = sources
    app, _ = open_page(tmp_path)
    app.button(key="nav-planning").click().run()
    data = ambiguous_exports()
    upload(app, data)
    choice = next(item for item in app.selectbox if item.label == "Kies de juiste brontoewijzing")
    assert len(choice.options) == 2
    assert not any(button.key == "prepare-export-set" for button in app.button)
    choice.select(tuple(data)).run()
    app.button(key="prepare-export-set").click().run()
    app.button(key="confirm-export-set").click().run()
    assert not app.exception and ("program", None) in calls
    assert target_bytes(folder) == data
