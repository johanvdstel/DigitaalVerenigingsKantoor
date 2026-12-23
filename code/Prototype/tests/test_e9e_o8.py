"""Initial and durable function configuration using only synthetic external files."""
import subprocess
import sys
from unittest.mock import patch
from dataclasses import replace

import pytest

from dvk.candidate_context import CandidateSourceError
from dvk.new_planning import NewPlanningApplicationService
from dvk.planning_configuration import CLASSIFICATIONS, provision_classifications
from dvk.planning_session import PlanningCandidateSources, PlanningSessionApplicationService
from dvk.shift_catalog import load_shift_catalog
from dvk.sportlink_exports import EXPORT_FILENAMES
from test_candidate_context_v05 import context, exports, propose
from test_e9e_c1 import WEEK
from test_new_planning_9a2 import open_page, sources
from test_volunteer_planning_integration_v05 import IDENTITY, seed_work, snapshot

EXTERNAL_ONLY = "SYNTH Externe functie"


def external_rules(folder):
    path = folder / CLASSIFICATIONS
    path.unlink()
    provision_classifications(folder)
    assert "Assistenttrainer Sen." in path.read_text()
    with path.open("a", encoding="utf-8") as file:
        file.write(f"functies,,{EXTERNAL_ONLY},Erkende onbetaalde vrijwilligersfunctie,true,true\n")
    return path


def current(db):
    with db.unit_of_work(migrate_schema=False) as uow:
        return uow.planning_sessions.get(), uow.planning_sessions.configuration("classifications")


@pytest.mark.parametrize("first", ["planning", "control"])
def test_empty_install_adopts_external_rules_in_both_entry_orders(sources, tmp_path, first):
    folder, calls = sources
    path = external_rules(folder)
    data = exports(
        members=[dict(pid=pid, born="01-01-1990", team="O17-1", number=number)
                 for pid, number in (("M1", "10"), ("M2", "10"), ("M3", "20"))],
        functions=[{"Rel. code": "M1", "Functie": "Assistenttrainer Sen."},
                   {"Rel. code": "M3", "Functie": EXTERNAL_ONLY}],
    )
    for dataset, payload in data.items():
        (folder / EXPORT_FILENAMES[dataset]).write_bytes(payload)
    definitions = folder / "shift_definitions.csv"
    definitions.write_text(definitions.read_text().replace("Bar Zo-Do", "Synthetische bar"))
    app, db = open_page(tmp_path)
    assert not db.path.exists()
    app.button(key=f"nav-{first}").click().run()
    assert not app.exception
    session, revision = current(db)
    assert session is None and revision.classification_csv == path.read_bytes().decode("utf-8-sig") and revision.loaded_at
    assert not any(kind in ("program", "volunteers") for kind, _ in calls)
    app.button(key="nav-sources").click().run()
    assert any(str(path) in caption.value for caption in app.caption)
    assert any(revision.digest[:12] in caption.value for caption in app.caption)
    assert any("Actief sinds" in caption.value for caption in app.caption)

    app.button(key="nav-control").click().run()
    app.date_input(key="duty-control-date").set_value(WEEK.start).run()
    control = app.session_state["local-duty-control"].dashboard
    assert [row.expected for row in control.rows] == ["0", "0", "0"]
    assert all(row.status == "afwijking" for row in control.rows)
    app.button(key="nav-planning").click().run()
    app.date_input(key="planning-from").set_value(WEEK.start).run()
    app.button(key="activate-planning").click().run()
    assert not app.exception
    assert any(d.service_type == "Synthetische bar" for d in current(db)[0].catalog.definitions)
    next(button for button in app.button if (button.key or "").startswith("planner-duty-")).click().run()
    assert any("Sportlink-urenverplichting wijkt" in warning.value for warning in app.warning)
    assert any((button.key or "").startswith("candidate-detail-") for button in app.button)
    stored = app.session_state["candidate-context"]
    assert stored.source.classification_csv == revision.classification_csv

    app.button(key="nav-sources").click().run()
    assert any("opgeslagen dienstencatalogus" in caption.value for caption in app.caption)

    path.write_text("ongeldig")
    calls.clear()
    fresh, _ = open_page(tmp_path)
    with patch("dvk.planning_configuration.read_configuration", side_effect=AssertionError("unexpected file read")):
        fresh.button(key="nav-planning").click().run()
        fresh.button(key="resume-planning").click().run()
        fresh.button(key="planner-review").click().run()
        assert not fresh.exception
    assert fresh.session_state["candidate-context"] == stored and calls == []
    app.button(key="nav-control").click().run()
    assert app.session_state["local-duty-control"].dashboard.source.classification_csv == revision.classification_csv
    subprocess.run([sys.executable, "-B", "-c", """
import sys
from dvk.persistence import SQLiteDatabase
from dvk.planning_runtime import prepare_planning
db = SQLiteDatabase(sys.argv[1])
assert prepare_planning(db)
with db.unit_of_work(migrate_schema=False) as uow:
    sessions = uow.planning_sessions
    revision = sessions.configuration("classifications")
    context = sessions.candidate_sources(sessions.get().session_id).context
    assert revision.digest == sys.argv[2] and revision.classification_csv == context.source.classification_csv
""", str(db.path), revision.digest], check=True, timeout=30)


@pytest.mark.parametrize("fault", ["missing", "unreadable", "invalid"])
def test_first_activation_requires_valid_file_and_can_recover(sources, tmp_path, fault):
    folder, calls = sources
    path = folder / CLASSIFICATIONS
    path.unlink()
    if fault == "unreadable":
        path.mkdir()
    elif fault == "invalid":
        path.write_text("ongeldig")
    app, db = open_page(tmp_path)
    for view in ("planning", "control"):
        app.button(key=f"nav-{view}").click().run()
        assert any("Databronnen" in error.value for error in app.error)
        assert current(db) == (None, None)
        assert not any(button.key == "activate-planning" for button in app.button)
    with pytest.raises(ValueError, match="Databronnen"):
        NewPlanningApplicationService(db, IDENTITY).start(
            period=WEEK, catalog=load_shift_catalog(), source_period="2026-2027",
            client_id="synthetic", progress=lambda message: None,
        )
    assert current(db) == (None, None) and calls == []
    if fault == "unreadable":
        path.rmdir()
    elif fault == "invalid":
        path.unlink()
    app.button(key="nav-sources").click().run()
    app.button(key="provision-classifications").click().run()
    assert not app.exception
    created = path.read_bytes()
    assert b"Assistenttrainer Sen." in created
    with pytest.raises(FileExistsError):
        provision_classifications(folder)
    app.button(key="nav-planning").click().run()
    assert current(db)[0] is None
    assert current(db)[1].classification_csv == created.decode()
    assert path.read_bytes() == created and not calls


def test_legacy_plan_requires_explicit_activation_but_can_resume(sources, tmp_path):
    folder, calls = sources
    external_rules(folder)
    app, db = open_page(tmp_path)
    original_context = context()
    with db.unit_of_work() as uow:
        sessions = PlanningSessionApplicationService(uow, IDENTITY)
        session = sessions.start(original_context.period, catalog=load_shift_catalog())
        sessions.save_candidate_sources(session.session_id, PlanningCandidateSources(original_context))
    seed_work(db, session.catalog.bindings(session.period)[0].service)
    before = snapshot(db)
    calls.clear()

    app.button(key="nav-planning").click().run()
    app.button(key="resume-planning").click().run()
    assert app.session_state["candidate-context"] == original_context
    app.button(key="nav-control").click().run()
    assert any("Databronnen" in error.value for error in app.error)
    app.button(key="nav-sources").click().run()
    app.button(key="load-candidate-sources").click().run()
    assert any("Databronnen" in error.value for error in app.error)
    app.button(key="reload-classifications").click().run()
    app.button(key="cancel-reload-classifications").click().run()
    assert current(db) == (session, None) and snapshot(db) == before and not calls
    app.button(key="reload-classifications").click().run()
    app.button(key="confirm-reload-classifications").click().run()
    assert current(db)[0] is None and current(db)[1].classification_csv
    assert not snapshot(db)[1] and not calls


def test_legacy_snapshot_without_classifications_cannot_assess_using_package():
    stored = context()
    with pytest.raises(CandidateSourceError, match="Databronnen"):
        propose(replace(stored, source=replace(stored.source, classification_csv=None)))
