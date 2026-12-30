"""Private per-installation state. All management transitions hold control.lock."""
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time

from .no_show import TZ

ROOT = Path("Development/DVK-Data/RPA-Work")
VERSION = 1


def now():
    return datetime.now(TZ).isoformat()


def regular(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (not kind(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400
            or (not directory and info.st_nlink != 1)):
        raise ValueError("Onveilige RPA-locatie.")
    return path


def base():
    folder = Path.home() / ROOT
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    regular(folder, True)
    if os.name != "nt" and (folder.stat().st_mode & 0o077 or folder.stat().st_uid != os.getuid()):
        raise ValueError("Controleer de toegangsrechten van de RPA-map.")
    return folder


def attempt_path(aid):
    if not isinstance(aid, str) or not re.fullmatch("[0-9a-f]{32}", aid):
        raise ValueError("Ongeldige poging.")
    folder = base() / aid
    if os.path.lexists(folder):
        regular(folder, True)
    return folder


@contextmanager
def lock(path, timeout=2):
    if os.path.lexists(path):
        regular(path)
    with path.open("a+b") as handle:
        deadline = time.monotonic() + timeout
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise BlockingIOError("RPA-beheer is bezet.") from exc
                time.sleep(.025)
        yield


def control():
    return lock(base() / "control.lock")


def _checksum(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def write(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as f:
            temporary = Path(f.name)
            json.dump({"version": VERSION, "data": data, "checksum": _checksum(data)}, f, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        from .export_set import _replace
        # A concurrent Windows reader may briefly deny delete sharing.
        deadline = time.monotonic() + 1
        while True:
            try:
                _replace(temporary, path)
                break
            except PermissionError:
                if os.name != "nt" or time.monotonic() >= deadline:
                    raise
                time.sleep(.025)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def read(path):
    if not os.path.lexists(path):
        return None
    regular(path)
    if path.stat().st_size > 131072:
        raise ValueError("Te grote RPA-registratie.")
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("version") != VERSION or not isinstance(doc.get("data"), dict):
        raise ValueError("Onbekende RPA-registratie.")
    if doc.get("checksum") != _checksum(doc["data"]):
        raise ValueError("Beschadigde RPA-registratie.")
    return doc["data"]


def active(aid=None):
    item = read(base() / "active.json")
    if item is not None:
        attempt_path(item.get("id"))
        if item.get("phase") not in {"starting", "running", "waiting", "publishing", "processing", "activating", "blocked", "ending"}:
            raise ValueError("Ongeldige RPA-status.")
    if aid is not None and (not item or aid != item["id"]):
        raise ValueError("Deze poging is niet meer actief.")
    return item


def save(item, phase, **fields):
    item.update(fields, phase=phase)
    write(base() / "active.json", item)


def history():
    data = read(base() / "history.json")
    return [] if data is None else data["entries"]


def finish(item, outcome, code=None, cleanup=()):
    aid = item["id"]
    folder = attempt_path(aid)
    if item["phase"] != "ending":
        save(item, "ending", outcome=outcome, code=code, ended=now(), cleanup=list(cleanup))
    if os.path.lexists(folder):
        regular(folder, True)
        shutil.rmtree(folder)
    entry = {key: item[key] for key in ("id", "started", "ended", "outcome", "code", "cleanup")}
    for key in ("step", "dataset", "number"):
        if key in item.get("last", {}):
            entry[key] = item["last"][key]
    if "counts" in item:
        entry["counts"] = item["counts"]
    if item.get("plan"):
        entry.update(published=bool(item.get("published")), activated=bool(item.get("activated")),
                     manual=bool(item.get("manual")), previous=bool(item["plan"]["previous"]),
                     fallback=(outcome == "mislukt" and not item.get("published")
                               and item.get("code") not in {"STALE", "RESTORED", "PUBLICATION_CHECK"}))
    entries = [entry] + [e for e in history() if e["id"] != aid]
    write(base() / "history.json", {"entries": entries[:10]})
    (base() / "active.json").unlink()
