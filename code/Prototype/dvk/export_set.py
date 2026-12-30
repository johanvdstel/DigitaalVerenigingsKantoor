"""Validate and replace the five local exports, with restartable rollback."""
from collections import Counter
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping
from hashlib import sha256
from io import StringIO
from itertools import permutations
import json
import os
import re
from pathlib import Path
import shutil
from uuid import uuid4

from .duty_control_presenter import EXPORTS, validate_export_bytes
from .export_metadata import METADATA_FILENAME, metadata_bytes
from .real_data_import import SportlinkRealDataAdapter
from .sportlink_exports import EXPORT_FILENAMES, EXPORT_TRANSACTION, ExportFileError, export_access


def _reject_duplicate_content(named_exports):
    names_by_content = {}
    for name, data in named_exports:
        names_by_content.setdefault(data, []).append(name)
    duplicates = [
        ", ".join(repr(name) for name in names)
        for names in names_by_content.values() if len(names) > 1
    ]
    if duplicates:
        raise ExportFileError(
            "De exportset bevat bestanden met identieke inhoud: "
            + " en ".join(f"({group})" for group in duplicates)
            + ". Selecteer één afzonderlijk exportbestand per bron."
        )


def possible_assignments(uploads):
    """Return all structurally valid one-to-one assignments and per-file options."""
    uploads = tuple(uploads)
    _reject_duplicate_content(uploads)
    options = []
    for name, data in uploads:
        matches = set()
        for dataset in EXPORT_FILENAMES:
            try:
                validate_export_bytes(data, dataset, name)
            except ValueError:
                continue
            matches.add(dataset)
        options.append(matches)
    choices = tuple(order for order in permutations(EXPORT_FILENAMES)
                    if all(dataset in matches for dataset, matches in zip(order, options))
                    ) if len(options) == len(EXPORT_FILENAMES) else ()
    return choices, tuple(options)


@dataclass(frozen=True)
class ExportSetValidation:
    record_counts: Mapping[str, int]
    signal_counts: Mapping[str, int]
    sha256: Mapping[str, str]
    profile: str


def validate_export_set(exports, profile="manual"):
    """Validate one assigned set without publishing or loading a planning session."""
    if set(exports) != set(EXPORT_FILENAMES):
        raise ExportFileError("Selecteer de volledige set van vijf exportbestanden.")
    _reject_duplicate_content((name, exports[key]) for key, name in EXPORT_FILENAMES.items())
    counts, hashes = {}, {}
    streams = {}
    for dataset, (label, argument) in EXPORTS.items():
        text, rows = validate_export_bytes(exports[dataset], dataset, label, profile=profile)
        counts[dataset] = len(rows)
        hashes[dataset] = sha256(exports[dataset]).hexdigest()
        streams[argument] = StringIO(text)
    result = SportlinkRealDataAdapter().load_exports(**streams, isolate_person_errors=True)
    signals = Counter(signal.dataset for signal in result.signals if signal.severity in {"ERROR", "WARNING"})
    return ExportSetValidation(MappingProxyType(counts), MappingProxyType(signals),
                               MappingProxyType(hashes), profile)


def export_signal_counts(exports, profile="manual"):
    return Counter(validate_export_set(exports, profile).signal_counts)


def _digest(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ExportFileError(f"Ongeldig doelbestand: {path.name}")
    try:
        return sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return None


def destination_state(folder):
    return {name: _digest(folder / name) for name in (*EXPORT_FILENAMES.values(), METADATA_FILENAME)}


def _durable_write(path, data):
    with path.open("wb") as target:
        if os.name != "nt":
            os.fchmod(target.fileno(), 0o600)
        target.write(data)
        target.flush()
        os.fsync(target.fileno())


def _replace(source, target):
    if os.name == "nt":
        from .windows_exports import replace_through
        replace_through(source, target)
    else:
        source.replace(target)
        _sync_directory(target.parent)


def _sync_directory(folder):
    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _finish(folder, stage):
    retired = folder / f".dvk-export-cleanup-{uuid4().hex}"
    _replace(stage, retired)
    shutil.rmtree(retired)


def _restore(folder, stage):
    journal_path = stage / "journal.json"
    if not journal_path.exists():
        # Publication only begins after a durable journal exists.
        _finish(folder, stage)
        return
    try:
        journal = json.loads(journal_path.read_text(encoding="utf-8"))
        old, new = journal["old"], journal["new"]
        if not isinstance(old, dict) or not isinstance(new, dict):
            raise ValueError
        csv_names = set(EXPORT_FILENAMES.values())
        if set(old) not in (csv_names, csv_names | {METADATA_FILENAME}) or new.keys() != old.keys():
            raise ValueError
        digests = [d for d in old.values() if d is not None] + list(new.values())
        if not all(isinstance(d, str) and re.fullmatch("[0-9a-f]{64}", d) for d in digests):
            raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise ExportFileError("Het herstelregister is ongeldig. Bronimport blijft geblokkeerd.") from exc
    current = {name: _digest(folder / name) for name in old}
    marker = stage / "committed"
    if os.path.lexists(marker):
        if marker.is_symlink() or not marker.is_file() or marker.stat().st_size != 0:
            raise ExportFileError("Ongeldige publicatiemarkering. Bronimport blijft geblokkeerd.")
        if current != new:
            raise ExportFileError("Een gepubliceerd exportbestand is extern gewijzigd. Controleer de exportmap.")
    else:
        for index, name in enumerate(old):
            previous = old[name]
            if current[name] not in {previous, new[name]}:
                raise ExportFileError("Een exportbestand is extern gewijzigd. Herstel vereist controle.")
            if current[name] != previous and previous is not None:
                if _digest(stage / f"old-{index}") != previous:
                    raise ExportFileError("Een herstelkopie ontbreekt of is gewijzigd.")
        for index, name in enumerate(old):
            previous = old[name]
            if current[name] == previous:
                continue
            if previous is None:
                if os.name == "nt":
                    _replace(folder / name, stage / f"discard-{index}")
                else:
                    (folder / name).unlink()
                    _sync_directory(folder)
            else:
                replacement = stage / "restore"
                _durable_write(replacement, (stage / f"old-{index}").read_bytes())
                _replace(replacement, folder / name)
    _finish(folder, stage)


def recover_export_set(folder):
    with export_access(folder, writing=True):
        stage = folder / EXPORT_TRANSACTION
        if stage.is_symlink() or (os.name == "nt" and getattr(stage, "is_junction", lambda: False)()) or not stage.is_dir():
            raise ExportFileError("Geen geldige onafgeronde DVK-exportvervanging gevonden.")
        _restore(folder, stage)


def publish_export_set(folder: Path, exports, *, confirmed, expected_state, profile="manual",
                       attempt_id=None, exported_at=None, season_id=None, season_start=None, season_end=None):
    exports = dict(exports)
    if not confirmed or set(exports) != set(EXPORT_FILENAMES):
        raise ExportFileError("Bevestig de volledige set van vijf exportbestanden.")
    validation = validate_export_set(exports, profile)
    with export_access(folder, writing=True):
        stage = folder / EXPORT_TRANSACTION
        if os.path.lexists(stage):
            raise ExportFileError("Herstel eerst de onafgeronde exportvervanging.")
        old = destination_state(folder)
        if old != expected_state:
            raise ExportFileError("De doelbestanden zijn gewijzigd. Controleer opnieuw vóór bevestiging.")
        payload = {name: exports[key] for key, name in EXPORT_FILENAMES.items()}
        payload[METADATA_FILENAME] = metadata_bytes(
            validation, attempt_id=attempt_id, exported_at=exported_at, season_id=season_id,
            season_start=season_start, season_end=season_end)
        stage.mkdir(mode=0o700)
        try:
            new = {}
            for index, (name, data) in enumerate(payload.items()):
                new[name] = sha256(data).hexdigest()
                _durable_write(stage / f"new-{index}", data)
                if old[name] is not None:
                    previous = (folder / name).read_bytes()
                    if sha256(previous).hexdigest() != old[name]:
                        raise ExportFileError("De doelbestanden zijn gewijzigd. Controleer opnieuw.")
                    _durable_write(stage / f"old-{index}", previous)
            _durable_write(stage / "prepared", json.dumps({"old": old, "new": new}).encode())
            _replace(stage / "prepared", stage / "journal.json")
            if os.name != "nt":
                _sync_directory(folder)
            for index, name in enumerate(old):
                if _digest(folder / name) != old[name]:
                    raise ExportFileError("De doelbestanden zijn gewijzigd. Controleer de exportmap.")
                _replace(stage / f"new-{index}", folder / name)
            _durable_write(stage / "published", b"")
            _replace(stage / "published", stage / "committed")
        except (ValueError, OSError):
            try:
                _restore(folder, stage)
            except (ValueError, OSError) as exc:
                raise ExportFileError("Vervanging mislukt. Herstel vereist; bronimport blijft geblokkeerd.") from exc
            raise ExportFileError("Vervanging mislukt. De eerdere exportset is behouden of hersteld.") from None
        _finish(folder, stage)
