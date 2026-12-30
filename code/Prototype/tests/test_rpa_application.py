"""Integration with the real publication boundary, exclusively synthetic sources."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import time

import pytest

from dvk import rpa_application as app, rpa_state as state, export_set
from dvk.export_metadata import METADATA_FILENAME
from dvk.rpa_export import RpaAttemptResult
from dvk.rpa_sportlink import Season
from test_a4_export_metadata import rpa_inputs


@pytest.fixture
def waiting(monkeypatch):
    monkeypatch.setattr(app, "runtime_error", lambda: None)
    monkeypatch.setattr(app, "start_supervisor", lambda path: None)
    aid = app.start()
    item = state.active(aid)
    folder = state.attempt_path(aid)
    out = folder / "work" / "exports"
    out.mkdir()
    data, options = rpa_inputs()
    for key, name in app.EXPORT_FILENAMES.items():
        (out / name).write_bytes(data[key])
    result = RpaAttemptResult(aid, "success", tuple((k, "exports/"+n) for k,n in app.EXPORT_FILENAMES.items()),
                              export_set.validate_export_set(data, "rpa"), options["exported_at"],
                              Season(options["season_id"], options["season_start"], options["season_end"]))
    state.write(folder / "result.json", result.to_dict())
    state.save(item, "running", stopped=True)
    app.receive(item, 0, False, False)
    assert state.active(aid)["phase"] == "waiting"
    return aid, folder, app.default_export_directory(), data


def test_reject_and_exclusion(waiting):
    aid, folder, dest, _ = waiting
    before = app.destination_state(dest)
    with pytest.raises(ValueError):
        app.start()
    with pytest.raises(ValueError):
        app.cancel(aid)
    app.decide(aid, False)
    assert not folder.exists() and state.active() is None
    assert state.history()[0]["outcome"] == "verworpen"
    assert app.destination_state(dest) == before


def test_two_confirmations(waiting):
    aid, folder, dest, data = waiting

    def confirm():
        try:
            app.decide(aid, True)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(lambda _: confirm(), range(2))) == 1
    assert not folder.exists() and state.active() is None
    assert state.history()[0]["outcome"] == "gepubliceerd"
    assert json.loads((dest / METADATA_FILENAME).read_bytes())["attempt_id"] == aid
    assert all((dest / name).read_bytes() == data[k] for k, name in app.EXPORT_FILENAMES.items())


@pytest.mark.parametrize("change", ["csv", "target", "metadata", "directory", "path", "id",
                                     "hash", "counts", "signals", "season", "json", "additional"])
def test_stale_result(waiting, change):
    aid, folder, dest, _ = waiting
    path = folder / "result.json"
    obj = state.read(path)
    if change == "csv":
        (folder / "work/exports/Leden.csv").write_bytes(b"changed")
    elif change == "target":
        (dest / "Leden.csv").write_bytes(b"manual")
    elif change == "metadata":
        (dest / METADATA_FILENAME).write_text("{}")
    elif change == "directory":
        app.configure(str(folder.parent.parent))
    elif change == "json":
        path.write_text("{")
    else:
        if change == "path":
            obj["files"]["leden"] = "../other"
        elif change == "id":
            obj["attempt_id"] = "other"
        elif change == "season":
            obj["season_id"] = "2001/2002"
        elif change == "additional":
            obj["published_at"] = state.now()
        else:
            field = dict(hash="sha256", counts="record_counts", signals="signal_counts")[change]
            obj["validation"][field]["leden"] = 99
        state.write(path, obj)
    before = app.destination_state(dest)
    app.decide(aid, True)
    assert state.history()[0]["code"] == "STALE"
    assert app.destination_state(dest) == before and not folder.exists()


@pytest.mark.parametrize("committed", [True, False])
def test_interrupted_publication(waiting, committed, monkeypatch):
    aid, folder, dest, _ = waiting
    replace = export_set._replace

    def interrupt(src, dst):
        replace(src, dst)
        if dst.name == ("committed" if committed else "Leden.csv"):
            raise SystemExit

    with monkeypatch.context() as patch:
        patch.setattr(export_set, "_replace", interrupt)
        with pytest.raises(SystemExit):
            app.decide(aid, True)
    app.recover()
    assert state.history()[0]["outcome"] == ("gepubliceerd" if committed else "mislukt")
    assert not folder.exists() and not (dest / app.EXPORT_TRANSACTION).exists()


def test_runtime_failure_and_retention(monkeypatch):
    monkeypatch.setattr(app, "runtime_error", lambda: "CHROME_MISSING")
    attempts = [app.start() for _ in range(12)]
    assert [row["id"] for row in state.history()] == attempts[:-11:-1]
    assert str(Path.home()) not in json.dumps(state.history())


def test_unconfirmed_termination_blocks(waiting):
    aid, _, _, _ = waiting
    state.save(state.active(), "running", stopped=False)
    app.recover()
    assert state.active()["phase"] == "blocked"
    with pytest.raises(ValueError):
        app.start()


def test_damaged_control_record():
    (state.base() / "active.json").write_text("{")
    with pytest.raises(ValueError):
        app.start()


def test_concurrent_process_starts():
    code = """from dvk import rpa_application as a
a.runtime_error=lambda:None
a.start_supervisor=lambda path:None
try:a.start()
except ValueError:raise SystemExit(4)
"""
    processes = [subprocess.Popen([sys.executable, "-c", code]) for _ in range(2)]
    assert sorted(p.wait(timeout=20) for p in processes) == [0, 4]
    assert state.active()["phase"] == "starting"


def test_invalid_progress_and_stale_request(waiting):
    aid, folder, *_ = waiting
    state.write(folder / "status.json", {"attempt_id": "other", "step": "login"})
    with pytest.raises(ValueError):
        app.progress(state.active())
    with pytest.raises(ValueError):
        app.decide("old", True)
    assert state.active(aid)["phase"] == "waiting"


def test_planning_progress_across_independent_views(waiting, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(app, "recover", lambda: None)
    aid, folder, *_ = waiting
    item = state.active()

    def screen(title, controls):
        view = AppTest.from_string(f"from dvk.rpa_ui import progress\nprogress('{aid}')").run(timeout=10)
        assert not view.exception
        assert title in view.info[0].value
        assert [b.label for b in view.button] == controls

    state.save(item, "running")
    state.write(folder / "status.json", dict(attempt_id=aid, step="login", dataset=None, number=0))
    screen("Meld je aan bij Sportlink.", ["Afbreken"])
    for n in range(1, 6):
        state.write(folder / "status.json", dict(attempt_id=aid, step="search", dataset="leden", number=n))
        view = AppTest.from_string(f"from dvk.rpa_ui import progress; progress('{aid}')").run(timeout=10)
        assert view.get("progress")[0].proto.text == f"Sportlink-gegevens ophalen ({n} van 5)."
    for phase in ("waiting", "publishing", "processing"):
        state.save(item, phase)
        screen("De brongegevens worden vernieuwd.", ["Afbreken"])
    state.save(item, "activating")
    screen("De nieuwe planning wordt voorbereid.", [])


def test_lost_supervisor_after_complete_handoff(waiting):
    _, folder, dest, _ = waiting
    before = app.destination_state(dest)
    app.recover()
    assert state.active() is None and not folder.exists()
    assert state.history()[0]["code"] == "OWNER_LOST"
    assert app.destination_state(dest) == before


def test_worker_gate_and_progress(waiting):
    aid, folder, *_ = waiting
    script = """import runpy, sys
from dvk import rpa_export as component
def synthetic(attempt, *, progress, cancel_requested, **options):
    assert not cancel_requested()
    progress(dict(attempt_id=attempt.attempt_id, step='login', dataset=None, number=0))
    return component.RpaAttemptResult(attempt.attempt_id,'cancelled')
component.run_export_attempt = synthetic
runpy.run_module('dvk.rpa_worker',run_name='__main__')
"""
    command = [sys.executable, "-c", script, str(folder)]
    assert subprocess.run(command, input=b"").returncode == 1
    assert not (folder / "status.json").exists()
    subprocess.run(command, input=b"G", check=True)
    assert app.progress(state.active(aid))["step"] == "login"
    assert state.read(folder / "result.json")["outcome"] == "cancelled"


def test_distribution_requirements():
    import tomllib
    root = Path(__file__).resolve().parents[1]
    requirements = tomllib.loads((root / "pyproject.toml").read_text())["project"]["dependencies"]
    assert "playwright==1.66.1" in requirements
    for arch in ("arm64", "x86_64"):
        pins = (root.parents[1] / "install/macos" / f"runtime-{arch}.txt").read_text()
        assert pins.count("--hash=sha256:") == 35
        assert "playwright==1.66.1 " in pins and "greenlet==3.5.6 " in pins


def test_corrupt_valid_json_cannot_release_attempt(waiting):
    aid, folder, *_ = waiting
    path = state.base() / "active.json"
    doc = json.loads(path.read_text())
    doc["data"]["phase"] = "ending"
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        app.recover()
    with pytest.raises(ValueError):
        app.start()
    assert folder.exists()


def test_no_free_text_from_failed_worker(waiting):
    aid, folder, *_ = waiting
    item = state.active(aid)
    state.save(item, "running")
    state.write(folder / "result.json", dict(error_code="SECRET", cleanup_errors=["SECRET"]))
    app.receive(item, 1, False, False)
    assert "SECRET" not in json.dumps(state.history())


def test_cleanup_failure_after_commit(waiting, monkeypatch):
    aid, _, dest, _ = waiting
    original = export_set.shutil.rmtree

    def cleanup(path, *args, **kw):
        if Path(path).name.startswith(".dvk-export-cleanup-"):
            raise OSError
        return original(path, *args, **kw)

    monkeypatch.setattr(export_set.shutil, "rmtree", cleanup)
    app.decide(aid, True)
    row = state.history()[0]
    assert (row["outcome"], row["code"]) == ("gepubliceerd", "PUBLICATION_CHECK")
    assert json.loads((dest / METADATA_FILENAME).read_bytes())["attempt_id"] == aid


def test_unknown_workspace_is_preserved_and_blocks_start(waiting):
    aid, folder, *_ = waiting
    (state.base() / "active.json").unlink()
    with pytest.raises(ValueError):
        app.start()
    assert folder.exists()


def test_published_freshness_without_loading(waiting):
    from dvk.export_metadata import read_export_metadata
    aid, _, dest, _ = waiting
    app.decide(aid, True)
    with app.export_access(dest):
        meta, status = read_export_metadata(dest)
    assert status == "verified" and meta.attempt_id == aid
    (dest / "Teams.csv").write_bytes(b"modified")
    with app.export_access(dest):
        assert read_export_metadata(dest) == (None, "hash_mismatch")
