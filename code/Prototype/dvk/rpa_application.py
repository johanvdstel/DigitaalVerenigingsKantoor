"""Management boundary for the local DVK installation. No Streamlit dependency."""
from datetime import datetime
import hashlib
from importlib.metadata import version, PackageNotFoundError
import json
import os
from pathlib import Path
from uuid import uuid4

from . import rpa_state as state
from .export_metadata import ExportMetadata, METADATA_FILENAME
from .export_set import destination_state, publish_export_set, recover_export_set, validate_export_set
from .no_show import TZ
from .rpa_export import RpaAttemptResult
from .rpa_platform import CHROME
from .rpa_process import start_supervisor
from .sportlink_exports import (EXPORT_FILENAMES, EXPORT_TRANSACTION, default_export_directory,
                                export_access, save_export_directory)

STEPS = ("prepare", "runtime", "chrome", "login", "navigate", "filters", "season", "search",
         "columns", "columns_verified", "download", "validate_file", "file_ready",
         "validate_set", "logout", "cleanup", "handoff")
ERRORS = (ValueError, KeyError, TypeError, OSError, OverflowError, RecursionError)


def runtime_error():
    try:
        if version("playwright") != "1.66.1":
            return "PLAYWRIGHT_VERSION"
    except (PackageNotFoundError, OSError):
        return "PLAYWRIGHT_UNAVAILABLE"
    if os.name == "nt":
        candidates = [Path(os.environ[k]) / "Google/Chrome/Application/chrome.exe"
                      for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if k in os.environ]
    else:
        candidates = [CHROME]
    return None if any(p.is_file() for p in candidates) else "CHROME_MISSING"


def configure(value):
    with state.control():
        item = state.active()
        if item and (item.get("plan") or item["phase"] == "publishing"):
            raise ValueError("Rond eerst de publicatie of het herstel af.")
        return save_export_directory(value)


def fallback_available():
    rows = state.history()
    return bool(rows and rows[0].get("fallback")) or bool(runtime_error())


def start_planning(database, period, previous, manual=None):
    from .new_planning import NewPlanningApplicationService, planner_identity
    from .sportlink_config import load_sportlink_client_id
    load_sportlink_client_id()
    with database.unit_of_work() as uow:
        uow.begin_planning_write()
        service = NewPlanningApplicationService(database, planner_identity())
        plan = service.snapshot(uow, period, previous)
        return start(plan, manual)


def start(plan=None, manual=None):
    with state.control():
        if state.active() is not None or any(
                len(p.name) == 32 and p.is_dir() for p in state.base().iterdir()):
            raise ValueError("Er is nog een onafgehandelde poging.")
        directory = default_export_directory().resolve(strict=True)
        if directory.is_relative_to(state.base()) or state.base().is_relative_to(directory):
            raise ValueError("Kies een afzonderlijke exportmap.")
        with export_access(directory):
            before = destination_state(directory)
        aid = uuid4().hex
        folder = state.attempt_path(aid)
        item = dict(id=aid, started=state.now(), directory=str(directory), before=before)
        if plan:
            item["plan"] = plan
        if manual:
            data, expected, season = manual
            if not plan or not fallback_available() or expected != before:
                raise ValueError("Controleer de handmatige terugval en bestemming opnieuw.")
            validation = validate_export_set(data)
            item.update(manual=True, hashes=dict(validation.sha256),
                        counts=dict(validation.record_counts), season=season)
        state.save(item, "starting")
        try:
            error = None if manual else runtime_error()
            if error:
                state.finish(item, "mislukt", error)
                return aid
            folder.mkdir(mode=0o700)
            (folder / "work").mkdir(mode=0o700)
            if manual:
                for key, name in EXPORT_FILENAMES.items():
                    (folder / "work" / name).write_bytes(data[key])
            start_supervisor(folder)
        except OSError:
            state.finish(item, "mislukt", "START_FAILED")
        return aid


def cancel(aid):
    # Dedicated gate keeps cancellation available during the publication lock.
    with state.lock(state.base() / "cancel.lock"):
        item = state.active(aid)
        if item["phase"] not in ("starting", "running") and not (
                item.get("plan") and item["phase"] in ("waiting", "processing", "publishing")):
            raise ValueError("Afbreken is niet meer mogelijk.")
        (state.regular(state.attempt_path(aid), True) / "cancel.request").touch(exist_ok=False)


def progress(item):
    path = state.regular(state.attempt_path(item["id"]), True) / "status.json"
    event = state.read(path)
    if event is None:
        return {}
    if (event.get("attempt_id") != item["id"] or event.get("step") not in STEPS
            or event.get("dataset") not in (None, *EXPORT_FILENAMES)
            or type(event.get("number")) is not int or not 0 <= event["number"] <= 5):
        raise ValueError("Ongeldige voortgang.")
    return {k: event[k] for k in ("step", "dataset", "number")}


def _digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def verified(item):
    aid = item["id"]
    folder = state.regular(state.attempt_path(aid), True)
    obj = state.read(folder / "result.json")
    expected = RpaAttemptResult(aid, "success").to_dict()
    if (not obj or obj.keys() != expected.keys() or obj["attempt_id"] != aid
            or obj["outcome"] != "success" or obj["cleanup_errors"] != []
            or any(obj[k] is not None for k in ("error_code", "failed_step"))
            or obj["files"] != {k: "exports/" + v for k, v in EXPORT_FILENAMES.items()}):
        raise ValueError("Ongeldige overdracht.")
    if item["phase"] == "waiting" and item.get("seal") != _digest(obj):
        raise ValueError("De overdracht is gewijzigd.")
    work = state.regular(folder / "work", True)
    exports = state.regular(work / "exports", True)
    if set(work.iterdir()) != {exports} or {p.name for p in exports.iterdir()} != set(EXPORT_FILENAMES.values()):
        raise ValueError("Afwijkende werkmap.")
    data = {k: state.regular(exports / v).read_bytes() for k, v in EXPORT_FILENAMES.items()}
    result = validate_export_set(data, profile="rpa")
    check = dict(profile="rpa", sha256=dict(result.sha256), record_counts=dict(result.record_counts),
                 signal_counts=dict(result.signal_counts))
    if _digest(obj["validation"]) != _digest(check):
        raise ValueError("Afwijkende bestanden.")
    meta = ExportMetadata.from_dict(dict(
        schema_version=1, origin="rpa", attempt_id=aid, published_at=state.now(),
        record_counts=check["record_counts"], sha256=check["sha256"],
        **{k: obj[k] for k in ("exported_at", "season_id", "season_start", "season_end")}))
    if item["phase"] == "waiting" and (
            meta.sha256 != item["hashes"] or meta.record_counts != item["counts"]
            or meta.season_id != item["season"] or obj["exported_at"] != item["exported"]
            or check["signal_counts"] != item["signals"]):
        raise ValueError("De bevestigingsgegevens zijn gewijzigd.")
    return obj, meta, data


WORKER_CODES = frozenset("""
AMBIGUOUS_COLUMN AMBIGUOUS_CONTROL AMBIGUOUS_DASHBOARD BROWSER_ACTION_FAILED
BROWSER_CLOSE_FAILED CANCELLED CHROME_START_FAILED COLUMNS_NOT_APPLIED
COLUMNS_NOT_CONFIRMED COLUMN_DISABLED COLUMN_LIST_CHANGED COLUMN_LIST_OPEN
CONTEXT_CLOSE_FAILED COUNT_CHANGED COUNT_MISMATCH COUNT_UNKNOWN
DOWNLOAD_CLEANUP_FAILED DOWNLOAD_FAILED DOWNLOAD_TIMEOUT EXPORT_CLEANUP_FAILED
FILE_CHANGED FILTER_NOT_CONFIRMED HANDOFF_FAILED INCOMPLETE_COLUMNS
INCOMPLETE_DOWNLOAD INVALID_FILE INVALID_SET INVALID_WORKSPACE
LOGIN_FAILED LOGIN_TIMEOUT LOGOUT_FAILED MISSING_COLUMN
NO_COLUMN_CONTROL NO_COLUMN_LIST NO_COLUMN_PANEL NO_DOWNLOAD_CONTROL
NO_EXPORT_CONTROL NO_SEARCH PLAYWRIGHT_STOP_FAILED PLAYWRIGHT_UNAVAILABLE
SEASON_CHANGED SEASON_NOT_CONFIRMED SESSION_LOST UNEXPECTED_DOWNLOAD
UNEXPECTED_FILENAME UNKNOWN_COLUMN_CONTROL UNKNOWN_CONFIRMATION UNKNOWN_FILTER
UNKNOWN_SEASON_CONTROL
""".split())


def _code(value):
    return value if isinstance(value, str) and value in WORKER_CODES else "WORKER_FAILED"


def receive(item, rc, forced, lost):
    folder = state.attempt_path(item["id"])
    try:
        item["last"] = progress(item)
        obj = state.read(folder / "result.json") or {}
        cleanup = [_code(v) for v in obj.get("cleanup_errors", [])]
        if lost or forced or (folder / "cancel.request").exists() or obj.get("outcome") == "cancelled":
            reason = "OWNER_LOST" if lost else "FORCED" if forced else "CANCELLED"
            outcome = "afgebroken"
        elif rc or obj.get("outcome") != "success":
            outcome, reason = "mislukt", _code(obj.get("error_code"))
        else:
            obj, meta, _ = verified(item)
            state.save(item, "waiting", seal=_digest(obj), counts=meta.record_counts,
                       signals=obj["validation"]["signal_counts"], hashes=meta.sha256,
                       season=meta.season_id, exported=obj["exported_at"])
            return
    except ERRORS:
        outcome, reason, cleanup = "mislukt", "INVALID_RESULT", []
    state.finish(item, outcome, reason, cleanup)


def _settle(item):
    # A committed journal can survive a cleanup error. Recovery must run before
    # classifying the result. Never replay a publication after interruption.
    target = Path(item["directory"])
    try:
        if target.resolve(strict=True) != target:
            raise ValueError
        if os.path.lexists(target / EXPORT_TRANSACTION):
            recover_export_set(target)
        with export_access(target):
            after = destination_state(target)
            ok = False
            if after[METADATA_FILENAME]:
                raw = (target / METADATA_FILENAME).read_bytes()
                if after != item["before"]:
                    meta = ExportMetadata.from_dict(json.loads(raw))
                    ok = (meta.attempt_id == item["id"] and meta.origin == ("manual" if item.get("manual") else "rpa")
                          and meta.sha256 == item["hashes"] and meta.record_counts == item["counts"]
                          and (item.get("manual") or meta.exported_at.isoformat() == item["exported"])
                          and all(after[name] == meta.sha256[k] for k, name in EXPORT_FILENAMES.items()))
            if not ok and after != item["before"]:
                raise ValueError
    except ERRORS:
        state.save(item, "publishing", code="RECOVERY_REQUIRED")
        return
    if ok and item.get("plan"):
        state.save(item, "processing", published=True)
        return
    state.finish(item, "gepubliceerd" if ok else "mislukt",
                 item.get("code") if ok else "RESTORED")


def decide(aid, publish, *, supervised=False):
    with state.control():
        item = state.active(aid)
        if item["phase"] != "waiting" or bool(item.get("plan")) != supervised:
            raise ValueError("Deze set wacht niet op bevestiging.")
        if supervised and (state.attempt_path(aid) / "cancel.request").exists():
            state.finish(item, "afgebroken", "CANCELLED")
            return
        if not publish:
            state.finish(item, "verworpen")
            return
        try:
            if item.get("manual"):
                work = state.regular(state.attempt_path(aid) / "work", True)
                data = {k: state.regular(work / name).read_bytes() for k, name in EXPORT_FILENAMES.items()}
                if dict(validate_export_set(data).sha256) != item["hashes"]:
                    raise ValueError
                options = {}
            else:
                _, meta, data = verified(item)
                options = dict(profile="rpa", exported_at=meta.exported_at, season_id=meta.season_id,
                               season_start=meta.season_start, season_end=meta.season_end)
            target = default_export_directory().resolve(strict=True)
            with export_access(target):
                if str(target) != item["directory"] or destination_state(target) != item["before"]:
                    raise ValueError
        except ERRORS:
            state.finish(item, "mislukt", "STALE")
            return
        state.save(item, "publishing")
        try:
            publish_export_set(target, data, confirmed=True, expected_state=item["before"],
                               attempt_id=aid, **options)
        except ERRORS:
            item["code"] = "PUBLICATION_CHECK"
        _settle(item)


def recover():
    if not os.path.lexists(Path.home() / state.ROOT / "active.json"):
        return
    with state.control():
        item = state.active()
        if not item:
            return
        phase = item["phase"]
        if phase == "ending":
            state.finish(item, item["outcome"])
        elif phase == "publishing":
            _settle(item)
        elif phase in ("starting", "running", "waiting", "processing", "activating"):
            try:
                with state.lock(state.base() / "supervisor.lock", 0):
                    if phase in ("processing", "activating") and item.get("stopped"):
                        from .planning_worker import complete
                        complete(item, True, False)
                    elif item.get("stopped"):
                        state.finish(item, "afgebroken", "OWNER_LOST")
                    elif phase == "starting":
                        if (datetime.now(TZ) - datetime.fromisoformat(item["started"])).total_seconds() > 30:
                            state.finish(item, "mislukt", "START_FAILED")
                    else:
                        state.save(item, "blocked", code="PROCESS_UNCONFIRMED")
            except BlockingIOError:
                return
