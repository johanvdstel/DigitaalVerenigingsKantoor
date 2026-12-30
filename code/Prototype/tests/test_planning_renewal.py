"""Synthetic handoff through real publication and final SQLite commit."""
import threading

import pytest

from dvk import planning_worker as worker, rpa_application as app, rpa_state as state
from dvk import rpa_process, export_set
from dvk.new_planning import NewPlanningApplicationService, planner_identity
from dvk.persistence import SQLiteDatabase
from dvk.planning_session import PlanningSessionApplicationService
from dvk.programma_client import SportlinkProgrammaClient, ProgrammaFetchError
from dvk.vrijwilligers_client import SportlinkVrijwilligersClient, VrijwilligersFetchError
from test_rpa_application import waiting
from test_volunteer_planning_integration_v05 import PERIOD, seed_work, snapshot


@pytest.fixture
def real_renewal(tmp_path, monkeypatch):
    db = SQLiteDatabase(tmp_path / "dvk_v05.sqlite")
    monkeypatch.setattr(worker, "database", lambda: db)
    identity = planner_identity()
    service = NewPlanningApplicationService(db, identity)
    with db.unit_of_work() as uow:
        sessions = PlanningSessionApplicationService(uow, identity)
        sessions.require_classifications()
        plan = service.snapshot(uow, PERIOD, None)
    old = service.activate(service.prepare(PERIOD, plan, "2026-2027", "synthetic", lambda _: None))
    seed_work(db, old.catalog.bindings(PERIOD)[0].service)
    with db.unit_of_work() as uow:
        plan = service.snapshot(uow, PERIOD, old.session_id)
    return db, plan


def saved(db):
    with db.unit_of_work(migrate_schema=False) as uow:
        session = uow.planning_sessions.get()
        return session, uow.planning_sessions.candidate_sources(session.session_id), snapshot(db)


@pytest.mark.parametrize("fault", ["login", "download", "validation", "publish", "csv", "volunteers",
                                   "program", "prepare", "commit", "cancel", "owner", None])
def test_transition(real_renewal, waiting, monkeypatch, fault):
    db, plan = real_renewal
    aid, folder, directory, data = waiting
    before = saved(db)
    item = state.active(aid)
    state.save(item, "waiting", plan=plan)
    with pytest.raises(ValueError):
        app.start_planning(db, PERIOD, plan["previous"])
    with pytest.raises(ValueError):
        app.configure(str(directory))
    with pytest.raises(ValueError), db.unit_of_work() as uow:
        uow.begin_planning_write()
    with pytest.raises(ValueError):
        app.decide(aid, True)

    def fail(*args, **kwargs):
        raise ValueError("synthetic private")

    if fault in ("login", "download", "validation"):
        state.save(item, "running")
        if fault == "validation":
            (folder / "work" / "exports" / "Leden.csv").write_bytes(b"bad")
        else:
            code = "LOGIN_FAILED" if fault == "login" else "DOWNLOAD_FAILED"
            state.write(folder / "result.json", dict(outcome="failed", error_code=code))
        app.receive(item, 0, False, False)
    else:
        if fault == "publish":
            monkeypatch.setattr(app, "publish_export_set", fail)
        if fault == "csv":
            monkeypatch.setattr("dvk.local_csv_sources.LocalCsvSourceApplicationService.load", fail)
        if fault == "volunteers":
            original = SportlinkVrijwilligersClient.fetch_rows
            calls = []

            def fail_second(self, **kwargs):
                calls.append(kwargs["task_code"])
                if len(calls) == 2:
                    raise VrijwilligersFetchError("synthetic private")
                return original(self, **kwargs)
            monkeypatch.setattr(SportlinkVrijwilligersClient, "fetch_rows", fail_second)
        if fault == "program":
            def bad_program(*args, **kwargs):
                raise ProgrammaFetchError("synthetic private", cause="transport")
            monkeypatch.setattr(SportlinkProgrammaClient, "fetch_rows", bad_program)
        if fault == "prepare":
            monkeypatch.setattr("dvk.new_planning.PlanningCandidateSources", fail)
        if fault == "commit":
            monkeypatch.setattr("dvk.persistence.sqlite.SQLiteUnitOfWork.commit", fail)
        if fault == "cancel":
            original = SportlinkProgrammaClient.fetch_rows

            def cancel(self, **kwargs):
                app.cancel(aid)
                return original(self, **kwargs)
            monkeypatch.setattr(SportlinkProgrammaClient, "fetch_rows", cancel)

        def monitor(path, command, ended, **kwargs):
            assert command[2] == "dvk.planning_worker"
            assert state.active()["published"]
            if fault == "owner":
                ended.set()
                return 1, True
            if fault:
                with pytest.raises((ValueError, InterruptedError, VrijwilligersFetchError)):
                    worker.run(path)
                return 1, False
            worker.run(path)
            return 0, False
        monkeypatch.setattr(rpa_process, "monitor", monitor)
        rpa_process.continue_planning(folder, threading.Event())
    assert state.active() is None and not folder.exists()
    row, = state.history()
    assert "private" not in str(row)
    assert row["published"] == (fault not in ("login", "download", "validation", "publish"))
    assert row["activated"] == (fault is None)
    if row["published"]:
        assert all((directory / name).read_bytes() == data[k] for k, name in app.EXPORT_FILENAMES.items())
    if fault == "volunteers":
        assert len(calls) == 2
    for reopened in (db, SQLiteDatabase(db.path)):
        if fault:
            assert saved(reopened) == before
        else:
            session, sources, current = saved(reopened)
            assert session.session_id == aid and not current[1]
            assert sources.context.metadata.attempt_id == aid


@pytest.mark.parametrize("runtime", [None, "CHROME_MISSING"])
def test_manual_independent_of_runtime(real_renewal, monkeypatch, runtime):
    db, plan = real_renewal
    directory = app.default_export_directory()
    from test_a4_export_metadata import rpa_inputs
    data, _ = rpa_inputs()
    manual = data, export_set.destination_state(directory), "2026-2027"
    monkeypatch.setattr(app, "runtime_error", lambda: runtime)
    monkeypatch.setattr(app, "start_supervisor", lambda _: None)
    aid = app.start_planning(db, PERIOD, plan["previous"], manual)
    with pytest.raises(ValueError):
        app.start_planning(db, PERIOD, plan["previous"])
    state.save(state.active(), "waiting", stopped=True)
    app.decide(aid, True, supervised=True)
    worker.run(state.attempt_path(aid))
    worker.complete(state.active(), False, False)
    assert saved(db)[0].session_id == aid
    assert state.history()[0]["activated"] and state.history()[0]["manual"]


@pytest.mark.parametrize("stop", ["cancel", "owner", "success"])
def test_supervised_api_subprocess(real_renewal, waiting, monkeypatch, stop):
    """Use the platform tree and actual worker, with both HTTP methods replaced in the child."""
    import sys
    import time
    db, plan = real_renewal
    before = saved(db)
    aid, folder, _, _ = waiting
    state.save(state.active(), "waiting", plan=plan)
    ready = db.path.parent / "ready"
    script = f"""
import sys,time
from pathlib import Path
assert sys.stdin.buffer.read(1) == b'G'
from dvk import planning_worker as worker
from dvk.programma_client import SportlinkProgrammaClient, ProgrammaFetchResult
from dvk.vrijwilligers_client import SportlinkVrijwilligersClient, VrijwilligersFetchResult
worker.database = lambda: worker.SQLiteDatabase({str(db.path)!r})
def program(self, **kw):
    Path({str(ready)!r}).touch()
    if {stop!r} != 'success':
        time.sleep(45)
    return ProgrammaFetchResult(())
SportlinkProgrammaClient.fetch_rows = program
SportlinkVrijwilligersClient.fetch_rows = lambda self, **kw: VrijwilligersFetchResult(kw['task_code'], ())
worker.run(Path({str(folder)!r}))
"""
    ended = threading.Event()
    real_monitor = rpa_process.monitor

    def monitor(path, command, event, *, tree_dir):
        return real_monitor(path, [sys.executable, "-c", script], event, grace=.4, tree_dir=tree_dir)
    monkeypatch.setattr(rpa_process, "monitor", monitor)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(rpa_process.continue_planning, folder, ended)
        deadline = time.monotonic() + 20
        while not ready.exists() and not future.done() and time.monotonic() < deadline:
            time.sleep(.05)
        if stop == "owner":
            ended.set()
        elif stop == "cancel":
            app.cancel(aid)
        future.result(timeout=15)
    assert ready.exists() and not folder.exists() and state.active() is None
    row = state.history()[0]
    assert row["published"]
    if stop == "success":
        assert row["activated"] and saved(db)[0].session_id == aid
    else:
        assert row["code"] == ("OWNER_LOST" if stop == "owner" else "FORCED")
        assert not row["activated"] and saved(db) == before


def test_ui_one_launch_across_navigation_and_second_tab(real_renewal, monkeypatch, tmp_path):
    from test_new_planning_9a2 import open_page
    db, plan = real_renewal
    started = []
    monkeypatch.setattr(app, "runtime_error", lambda: None)
    monkeypatch.setattr(app, "start_supervisor", started.append)
    page, _ = open_page(tmp_path)
    page.button(key="nav-planning").click().run()
    page.radio(key="planning-mode").set_value("Periode").run()
    page.date_input(key="planning-from").set_value(PERIOD.start).run()
    page.date_input(key="planning-until").set_value(PERIOD.end).run()
    page.button(key="activate-planning").click().run()
    assert not started
    page.button(key="confirm-close-planning").click().run()
    folder, = started
    item = state.active(folder.name)
    assert item["plan"] == plan
    from test_a4_export_metadata import rpa_inputs
    manual = rpa_inputs()[0], item["before"], "2026-2027"
    with pytest.raises(ValueError):
        app.start_planning(db, PERIOD, plan["previous"], manual)
    with state.lock(state.base() / "supervisor.lock"):
        state.save(item, "running")
        state.write(folder / "status.json", dict(attempt_id=folder.name, step="columns", dataset="leden", number=1))
        page.button(key="nav-sources").click().run()
        page.button(key="nav-planning").click().run()
        other, _ = open_page(tmp_path)
        other.button(key="nav-planning").click().run()
        for tab in (page, other):
            assert not tab.exception and not any(b.key == "activate-planning" for b in tab.button)
            assert tab.button(key="cancel-" + folder.name)
        assert len(started) == 1
        other.button(key="cancel-" + folder.name).click().run()
        assert (folder / "cancel.request").exists()
        app.receive(item, 1, False, False)
    page.run()
    assert any("tijdelijke indelingen zijn behouden" in msg.value for msg in page.warning)
    assert saved(db)[0].session_id == plan["previous"]


def test_recovery_after_sqlite_commit_does_not_repeat_apis(real_renewal, waiting, monkeypatch):
    db, plan = real_renewal
    aid, folder, *_ = waiting
    state.save(state.active(), "waiting", plan=plan)
    app.decide(aid, True, supervised=True)
    worker.run(folder)
    monkeypatch.setattr(SportlinkProgrammaClient, "fetch_rows", lambda *_a, **_kw: pytest.fail("repeat"))
    app.recover()
    app.recover()
    assert state.history()[0]["activated"] and saved(db)[0].session_id == aid
    assert not folder.exists()

@pytest.mark.parametrize("failure", ["invalid", "no_api"])
def test_manual_rejects_invalid_input_before_activation(real_renewal, monkeypatch, failure):
    from test_a4_export_metadata import rpa_inputs
    db, plan = real_renewal
    before = saved(db)
    target = app.default_export_directory()
    original = export_set.destination_state(target)
    data, _ = rpa_inputs()
    if failure == "invalid":
        data["leden"] = b"invalid"
    else:
        monkeypatch.delenv("SPORTLINK_CLIENT_ID")
    monkeypatch.setattr(app, "start_supervisor", lambda _: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError):
        app.start_planning(db, PERIOD, plan["previous"], (data, original, "2026-2027"))
    assert state.active() is None and saved(db) == before
    assert export_set.destination_state(target) == original
