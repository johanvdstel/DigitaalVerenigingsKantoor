"""One isolated Sportlink attempt. Only the caller may confirm and publish."""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import shutil
from typing import Callable

from . import rpa_sportlink as club
from .duty_control_presenter import validate_export_bytes
from .export_set import ExportSetValidation, validate_export_set
from .no_show import season_id
from .sportlink_exports import EXPORT_FILENAMES


@dataclass(frozen=True)
class ExportAttempt:
    attempt_id: str
    work_directory: Path


@dataclass(frozen=True)
class RpaAttemptResult:
    attempt_id: str
    outcome: str
    files: tuple[tuple[str, str], ...] = ()
    validation: ExportSetValidation | None = None
    exported_at: datetime | None = None
    season: club.Season | None = None
    failed_step: str | None = None
    error_code: str | None = None
    cleanup_errors: tuple[str, ...] = ()

    def to_dict(self):
        v = self.validation
        return dict(attempt_id=self.attempt_id, outcome=self.outcome, files=dict(self.files),
                    validation=None if v is None else dict(
                        record_counts=dict(v.record_counts), signal_counts=dict(v.signal_counts),
                        sha256=dict(v.sha256), profile=v.profile),
                    exported_at=self.exported_at.isoformat() if self.exported_at else None,
                    season_id=self.season.id if self.season else None,
                    season_start=self.season.start.isoformat() if self.season else None,
                    season_end=self.season.end.isoformat() if self.season else None,
                    failed_step=self.failed_step, error_code=self.error_code,
                    cleanup_errors=list(self.cleanup_errors))


def _start_playwright():
    from playwright.sync_api import sync_playwright
    return sync_playwright().start()


def _validate(key, download):
    _, rows = validate_export_bytes(download.data, key, key, profile="rpa")
    count = download.count
    if type(count) is not int or count < 0 or bool(count) != bool(rows):
        raise club.Stop("COUNT_MISMATCH")
    # Sportlink can count either people or registrations. A missing identifier
    # cannot prove a discrepancy in the number of distinct people.
    field = "Relatiecode" if key == "vrijwilligers_periode" else "Rel. code"
    codes = {row[field].strip() for row in rows}
    for value in (count, download.filename_count):
        if value is not None and (bool(value) != bool(rows) or value > len(rows)
                                  or ("" not in codes and value not in (len(rows), len(codes)))):
            raise club.Stop("COUNT_MISMATCH")
    return len(rows)


def run_export_attempt(attempt: ExportAttempt, *, progress: Callable[[dict], None],
                       cancel_requested: Callable[[], bool], chrome_executable: str | None = None) -> RpaAttemptResult:
    """The caller supplies a unique, empty private directory and an opaque ID."""
    root = attempt.work_directory
    downloads, output = root / "browser-downloads", root / "exports"
    browser = context = driver = page = None
    owns_downloads = owns_output = False
    errors = []
    step, key, number = "prepare", None, 0
    code = None
    files = []
    original_hashes = {}
    season = None

    def checkpoint():
        if cancel_requested():
            raise club.Cancelled()
        if browser is not None and (not browser.is_connected() or (page and page.is_closed())):
            raise club.Cancelled()

    def report(stage, **counts):
        nonlocal step
        step = stage
        checkpoint()
        progress(dict(attempt_id=attempt.attempt_id, step=step, dataset=key,
                      number=number, total=len(EXPORT_FILENAMES), **counts))
        checkpoint()

    def cleanup(error, action):
        try:
            action()
        except (Exception, KeyboardInterrupt):
            errors.append(error)

    try:
        report("prepare")
        if not attempt.attempt_id.strip() or root.is_symlink() or not root.is_dir() or any(root.iterdir()):
            raise club.Stop("INVALID_WORKSPACE")
        downloads.mkdir(mode=0o700)
        owns_downloads = True
        output.mkdir(mode=0o700)
        owns_output = True
        report("runtime")
        driver = _start_playwright()
        report("chrome")
        launch = {"executable_path": chrome_executable} if chrome_executable else {}
        browser = driver.chromium.launch(channel="chrome", headless=False, chromium_sandbox=True, **launch,
                                         downloads_path=str(downloads.resolve()), timeout=30000)
        context = browser.new_context(accept_downloads=True)
        context.set_default_timeout(12000)
        report("login")
        page = club.wait_for_login(context, checkpoint)
        received = []
        page.on("download", lambda item: received.append(item))
        for number, (key, name) in enumerate(EXPORT_FILENAMES.items(), 1):
            report("navigate")
            club.navigate_to_export(page, key, checkpoint)
            report("filters")
            club.apply_search_filters(page, key, checkpoint)
            if key == "vrijwilligers_periode":
                report("season")
                season = club.confirm_current_season(page, checkpoint)
            report("search")
            download = club.download_export(page, key, downloads, received, number,
                                            checkpoint, report)
            report("validate_file")
            records = _validate(key, download)
            path = output / name
            with path.open("xb") as stream:
                stream.write(download.data)
            original_hashes[key] = sha256(download.data).hexdigest()
            files.append((key, path.relative_to(root).as_posix()))
            report("file_ready", records=records, screen=download.count)

        exported_at = download.completed_at
        if not season or season.id != season_id(exported_at.date()):
            raise club.Stop("SEASON_CHANGED")
        report("validate_set")
        data = {k: (root / path).read_bytes() for k, path in files}
        validation = validate_export_set(data, profile="rpa")
        if validation.sha256 != original_hashes:
            raise club.Stop("FILE_CHANGED")
        report("logout")
    except (club.Cancelled, KeyboardInterrupt):
        code = "CANCELLED"
    except Exception as exc:
        code = exc.code if isinstance(exc, club.Stop) else {
            "runtime": "PLAYWRIGHT_UNAVAILABLE", "chrome": "CHROME_START_FAILED",
            "login": "LOGIN_FAILED", "validate_file": "INVALID_FILE",
            "validate_set": "INVALID_SET", "prepare": "INVALID_WORKSPACE",
        }.get(step, "BROWSER_ACTION_FAILED")
        try:
            checkpoint()
        except club.Cancelled:
            code = "CANCELLED"
        except Exception:
            pass
    finally:
        if page is not None:
            cleanup("LOGOUT_FAILED", lambda: club.logout(page))
            if "LOGOUT_FAILED" in errors:
                try:
                    if page.is_closed() or not browser.is_connected():
                        code = "CANCELLED"
                except Exception:
                    pass
        if context is not None:
            cleanup("CONTEXT_CLOSE_FAILED", context.close)
        if browser is not None:
            cleanup("BROWSER_CLOSE_FAILED", browser.close)
        if driver is not None:
            cleanup("PLAYWRIGHT_STOP_FAILED", driver.stop)
        if owns_downloads:
            cleanup("DOWNLOAD_CLEANUP_FAILED", lambda: shutil.rmtree(downloads))
            if downloads.exists() and "DOWNLOAD_CLEANUP_FAILED" not in errors:
                errors.append("DOWNLOAD_CLEANUP_FAILED")

    if not code and not errors:
        step = "handoff"
        try:
            if cancel_requested():
                raise club.Cancelled()
            if len(received) != len(files):
                raise club.Stop("UNEXPECTED_DOWNLOAD")
            for k, path in files:
                if sha256((root / path).read_bytes()).hexdigest() != validation.sha256[k]:
                    raise club.Stop("FILE_CHANGED")
            return RpaAttemptResult(attempt.attempt_id, "success", tuple(files), validation,
                                    exported_at, season)
        except (club.Cancelled, KeyboardInterrupt):
            code = "CANCELLED"
        except Exception as exc:
            code = exc.code if isinstance(exc, club.Stop) else "HANDOFF_FAILED"
    if owns_output:
        cleanup("EXPORT_CLEANUP_FAILED", lambda: shutil.rmtree(output))
    return RpaAttemptResult(attempt.attempt_id, "cancelled" if code == "CANCELLED" else "failed",
                            failed_step=step if code else "cleanup", error_code=code or errors[0],
                            cleanup_errors=tuple(errors))
