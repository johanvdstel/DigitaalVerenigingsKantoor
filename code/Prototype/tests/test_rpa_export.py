"""One-attempt lifecycle, isolated from Playwright and production data."""
from datetime import datetime
import json
from unittest.mock import Mock

import pytest

from dvk import rpa_export as app
from dvk import rpa_sportlink as club
from dvk.export_contracts import rpa_columns
from dvk.export_set import destination_state, validate_export_set
from dvk.no_show import TZ
from dvk.sportlink_exports import EXPORT_FILENAMES, default_export_directory
from test_candidate_context_v05 import exports, csv_bytes
from test_candidate_person_issues_v05 import rows

ORDER = ["leden", "functies", "commissies", "teams", "vrijwilligers_periode"]
PRIVATE = "private-screen-text"


@pytest.fixture
def attempt(tmp_path, monkeypatch):
    root = tmp_path / "attempt"
    root.mkdir()
    raw = exports()
    data = {k: csv_bytes(rpa_columns(k), rows(raw, k)) for k in raw}
    driver = Mock()
    browser = driver.chromium.launch.return_value
    context = browser.new_context.return_value
    page = Mock()
    page.is_closed.return_value = False
    monkeypatch.setattr(app, "_start_playwright", Mock(return_value=driver))
    monkeypatch.setattr(club, "wait_for_login", Mock(return_value=page))
    monkeypatch.setattr(club, "navigate_to_export", Mock())
    monkeypatch.setattr(club, "apply_search_filters", Mock())
    monkeypatch.setattr(club, "logout", Mock())
    now = datetime.now(TZ)
    year = int(club.season_id(now.date())[:4])
    season = club.Season(club.season_id(now.date()), club.date(year, 7, 1), club.date(year+1, 6, 30))
    monkeypatch.setattr(club, "confirm_current_season", Mock(return_value=season))

    def download(page, key, directory, received, number, checkpoint, report):
        report("columns")
        report("download")
        received.append(object())
        (directory / "scratch").write_bytes(b"synthetic")
        return club.Download(len(rows(data, key)), data[key], now)

    monkeypatch.setattr(club, "download_export", download)
    events = []
    calls = dict(progress=events.append, cancel_requested=lambda: False)

    def run():
        return app.run_export_attempt(app.ExportAttempt("attempt", root), **calls)

    return run, root, events, calls, driver, browser, context, page, data, now


def test_cold_attempt_is_isolated_and_serializable(attempt):
    run, root, events, _, driver, browser, context, page, data, now = attempt
    before = destination_state(default_export_directory())
    result = run()
    assert result.outcome == "success" and not result.cleanup_errors
    assert result.validation == validate_export_set(data, "rpa")
    assert result.exported_at == now and result.season.id == club.season_id(now.date())
    assert [k for k, _ in result.files] == ORDER
    assert [e["dataset"] for e in events if e["step"] == "file_ready"] == ORDER
    assert all(e["total"] == 5 for e in events)
    assert {k: (root / path).read_bytes() for k, path in result.files} == data
    assert [p.name for p in root.iterdir()] == ["exports"]
    assert destination_state(default_export_directory()) == before
    payload = json.dumps(result.to_dict())
    assert str(root) not in payload and "published_at" not in payload and "M1" not in payload
    driver.chromium.launch.assert_called_once_with(
        channel="chrome", headless=False, chromium_sandbox=True,
        downloads_path=str((root / "browser-downloads").resolve()), timeout=30000)
    browser.new_context.assert_called_once_with(accept_downloads=True)
    club.wait_for_login.assert_called_once()
    assert [c.args[1] for c in club.navigate_to_export.call_args_list] == ORDER
    assert [c.args[1] for c in club.apply_search_filters.call_args_list] == ORDER
    club.confirm_current_season.assert_called_once()
    club.logout.assert_called_once_with(page)
    for action in (context.close, browser.close, driver.stop):
        action.assert_called_once()


def test_zero_all_five(attempt):
    run, *_, data, now = attempt
    for key in data:
        data[key] = csv_bytes(rpa_columns(key), [])
    assert run().validation.record_counts == dict.fromkeys(ORDER, 0)


@pytest.mark.parametrize("count,records", [(0, 1), (1, 0), (None, 0), (False, 0), (2, 1)])
def test_unconfirmed_or_inconsistent_count(count, records):
    with pytest.raises(club.Stop, match="COUNT_MISMATCH"):
        app._validate("leden", club.Download(count, csv_bytes(rpa_columns("leden"), [{}]*records),
                                             datetime.now(TZ)))


def test_person_errors_do_not_block_handoff(attempt):
    run, *_, data, now = attempt
    member, = rows(data, "leden")
    data["leden"] = csv_bytes(rpa_columns("leden"), [member, member, {}])
    assert app._validate("leden", club.Download(1, data["leden"], now)) == 3
    result = run()
    assert result.outcome == "success" and result.validation.signal_counts["leden"] >= 2


@pytest.mark.parametrize("stage", ["prepare", "login", "filters", "columns", "download",
                                   "validate_file", "validate_set", "logout"])
def test_cooperative_cancel(attempt, stage):
    run, root, events, calls, *_ = attempt
    calls["cancel_requested"] = lambda: events and events[-1]["step"] == stage
    result = run()
    assert result.outcome == "cancelled" and not result.files and result.validation is None
    assert not list(root.iterdir())
    if stage not in ("prepare", "login"):
        club.logout.assert_called_once()


@pytest.mark.parametrize("failure", ["runtime", "browser", "lost", "login", "download", "header", "set"])
def test_failure_never_retries_or_leaks(attempt, monkeypatch, failure):
    run, root, events, _, driver, browser, context, page, data, now = attempt
    error = RuntimeError(PRIVATE)
    if failure == "runtime":
        app._start_playwright.side_effect = ImportError(PRIVATE)
    elif failure == "browser":
        driver.chromium.launch.side_effect = error
    elif failure == "lost":
        page.is_closed.return_value = True
    elif failure == "login":
        club.wait_for_login.side_effect = error
    elif failure == "download":
        monkeypatch.setattr(club, "download_export", Mock(side_effect=error))
    elif failure == "header":
        data["leden"] = csv_bytes(rpa_columns("leden")[:-1], [])
    else:
        monkeypatch.setattr(app, "validate_export_set", Mock(side_effect=error))
    result = run()
    assert result.outcome == ("cancelled" if failure == "lost" else "failed")
    assert result.error_code and not result.files and result.validation is None
    assert not list(root.iterdir()) and app._start_playwright.call_count == 1
    assert PRIVATE not in json.dumps([events, result.to_dict()])
    assert club.navigate_to_export.call_count <= (5 if failure == "set" else 1)


@pytest.mark.parametrize("failed", ["logout", "context", "browser", "driver", "cleanup", "all"])
def test_cleanup_gates_success_and_continues(attempt, monkeypatch, failed):
    run, root, _, _, driver, browser, context, *_ = attempt
    actions = dict(logout=club.logout, context=context.close, browser=browser.close, driver=driver.stop)
    for name, action in actions.items():
        if failed in (name, "all"):
            action.side_effect = RuntimeError(PRIVATE)
    original = app.shutil.rmtree

    def cleanup(path, *args, **kwargs):
        if path == root / "browser-downloads" and failed in ("cleanup", "all"):
            raise OSError(PRIVATE)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(app.shutil, "rmtree", cleanup)
    result = run()
    assert result.outcome == "failed" and not result.files and result.validation is None
    assert len(result.cleanup_errors) == (5 if failed == "all" else 1)
    assert PRIVATE not in str(result.to_dict()) and not (root / "exports").exists()
    for action in actions.values():
        action.assert_called_once()


def test_existing_workspace_untouched(attempt):
    run, root, *_ = attempt
    (root / "existing").write_bytes(b"keep")
    assert run().error_code == "INVALID_WORKSPACE"
    assert (root / "existing").read_bytes() == b"keep"
    app._start_playwright.assert_not_called()


def test_bytes_cannot_change_between_individual_and_set_validation(attempt):
    run, root, events, calls, *_ = attempt

    def change(event):
        if event["step"] == "validate_set":
            path = root / "exports" / EXPORT_FILENAMES["leden"]
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))

    calls["progress"] = change
    result = run()
    assert result.error_code == "FILE_CHANGED" and not result.files
    assert not list(root.iterdir())


def test_no_handoff_after_file_change_during_logout(attempt):
    run, root, *_ = attempt
    path = root / "exports" / EXPORT_FILENAMES["teams"]
    club.logout.side_effect = lambda page: path.write_bytes(b"changed")
    result = run()
    assert result.error_code == "FILE_CHANGED" and not result.files
    assert not list(root.iterdir())


def test_registration_and_person_counts_can_differ():
    key = "functies"
    data = csv_bytes(rpa_columns(key), [{"Rel. code": "M1"}] * 2)
    assert app._validate(key, club.Download(1, data, datetime.now(TZ), 2)) == 2
    with pytest.raises(club.Stop, match="COUNT_MISMATCH"):
        app._validate(key, club.Download(1, data, datetime.now(TZ), 0))


def test_cancel_after_login_still_logs_out(attempt):
    run, root, events, calls, driver, browser, context, page, *_ = attempt
    calls["cancel_requested"] = lambda: club.wait_for_login.called
    result = run()
    assert result.outcome == "cancelled" and not list(root.iterdir())
    club.logout.assert_called_once_with(page)
    browser.close.assert_called_once()
