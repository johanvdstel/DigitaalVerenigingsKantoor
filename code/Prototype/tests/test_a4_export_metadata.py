"""Publications and recovery in isolated export folders."""
from dataclasses import replace
from datetime import date, datetime, timezone
from hashlib import sha256
import json

import pytest

from dvk import export_set
from dvk.export_contracts import rpa_columns
from dvk.export_metadata import ExportMetadata, METADATA_FILENAME
from dvk.export_set import destination_state, publish_export_set, recover_export_set
from dvk.local_csv_sources import LocalCsvSourceApplicationService
from dvk.no_show import TZ, season_id
from dvk.persistence.candidate_sources import decode_sources, encode_sources
from dvk.planning_session import PlanningCandidateSources
from dvk.sportlink_exports import EXPORT_FILENAMES, EXPORT_TRANSACTION, ExportFileError, export_access
from test_candidate_context_v05 import context, csv_bytes, exports
from test_candidate_person_issues_v05 import rows


def publish(folder, files, **kwargs):
    publish_export_set(folder, files, confirmed=True, expected_state=destination_state(folder), **kwargs)


def rpa_inputs():
    files = exports()
    data = {k: csv_bytes(rpa_columns(k), rows(files, k)) for k in files}
    now = datetime.now(TZ)
    season = season_id(now.date())
    year = int(season[:4])
    return data, dict(profile="rpa", exported_at=now, season_id=season, attempt_id="rpa-1",
                      season_start=date(year, 7, 1), season_end=date(year + 1, 6, 30))


def test_manual_original_bytes_and_unknown_dates():
    local = LocalCsvSourceApplicationService()
    assert local.load().metadata_status == "missing"
    files = exports()
    files["leden"] += files["leden"].splitlines(keepends=True)[1]
    publish(local.directory, files)
    loaded = local.load()
    assert loaded.metadata_status == "verified"
    info = loaded.metadata
    assert info.record_counts["leden"] == 2 and info.record_counts["commissies"] == 0
    assert info.origin == "manual" and info.attempt_id and info.published_at <= loaded.loaded_at
    assert info.exported_at is info.season_id is info.season_start is info.season_end is None
    for key, name in EXPORT_FILENAMES.items():
        assert (local.directory / name).read_bytes() == files[key]
        assert info.sha256[key] == sha256(files[key]).hexdigest()
    assert loaded.exports["leden"] != files["leden"]  # BOM and CRLF normalized only in memory
    assert local.load(members_text="other").metadata_status == "source_mismatch"


def test_rpa_and_manual_share_the_same_boundary():
    local = LocalCsvSourceApplicationService()
    data, options = rpa_inputs()
    before = destination_state(local.directory)
    for field in ("exported_at", "attempt_id", "season_id", "season_start", "season_end"):
        with pytest.raises(ExportFileError):
            publish(local.directory, data, **{**options, field: None})
    with pytest.raises(ValueError, match="ontbrekende verplichte"):
        publish(local.directory, exports(), **options)
    with pytest.raises(ExportFileError):
        publish(local.directory, data, **{**options, "exported_at": datetime(2026, 1, 1)})
    assert before == destination_state(local.directory)
    publish(local.directory, data, **options)
    info = local.load().metadata
    assert info.origin == "rpa" and info.exported_at == options["exported_at"]
    assert info.season_id == options["season_id"]
    publish(local.directory, exports())
    assert local.load().metadata.exported_at is None


def test_season_boundary_uses_amsterdam_not_utc():
    files, _ = rpa_inputs()
    result = export_set.validate_export_set(files, "rpa")
    moment = datetime(2026, 6, 30, 22, tzinfo=timezone.utc)
    info = ExportMetadata(1, "attempt", "rpa", moment, moment, "2026/2027", date(2026, 7, 1),
                          date(2027, 6, 30), dict(result.record_counts), dict(result.sha256))
    info.check()
    earlier = moment.replace(hour=21, minute=59)
    with pytest.raises(ValueError):
        replace(info, exported_at=earlier).check()
    replace(info, exported_at=earlier, published_at=earlier, season_id="2025/2026",
            season_start=date(2025, 7, 1), season_end=date(2026, 6, 30)).check()


@pytest.mark.parametrize("fault", ["json", "version", "season", "hash", "count", "external", "zone"])
def test_invalid_metadata_does_not_block_load(fault):
    local = LocalCsvSourceApplicationService()
    folder = local.directory
    publish(folder, exports())
    path = folder / METADATA_FILENAME
    data = json.loads(path.read_bytes())
    if fault == "version":
        data["schema_version"] = 2
    elif fault == "season":
        data["season_id"] = "2026/2027"
    elif fault == "hash":
        data["sha256"]["leden"] = "0" * 64
    elif fault == "count":
        data["record_counts"]["leden"] += 1
    elif fault == "zone":
        data["published_at"] = "2026-07-01T10:00:00"
    elif fault == "external":
        member = folder / EXPORT_FILENAMES["leden"]
        member.write_bytes(member.read_bytes().replace(b"\r\n", b"\n"))
    path.write_text("{" if fault == "json" else json.dumps(data))
    loaded = local.load()
    assert loaded.metadata is None and loaded.metadata_status in {"invalid", "hash_mismatch", "count_mismatch"}
    assert context(loaded.exports).source.persons


def test_changed_metadata_blocks_stale_confirmation(tmp_path):
    before = destination_state(tmp_path)
    (tmp_path / METADATA_FILENAME).write_bytes(b"{}")
    with pytest.raises(ExportFileError, match="gewijzigd"):
        publish_export_set(tmp_path, exports(), confirmed=True, expected_state=before)
    assert not (tmp_path / EXPORT_TRANSACTION).exists()


@pytest.mark.parametrize("stop", [*(f"new-{i}" for i in range(6)), "published"])
def test_restore_including_preexisting_metadata(monkeypatch, stop):
    local = LocalCsvSourceApplicationService()
    folder = local.directory
    publish(folder, exports(), attempt_id="old")
    old = destination_state(folder)
    original = export_set._replace

    def interrupt(source, target):
        original(source, target)
        if source.name == stop:
            raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(export_set, "_replace", interrupt)
        with pytest.raises(KeyboardInterrupt):
            publish(folder, {k: b.replace(b"\r\n", b"\n") for k, b in exports().items()}, attempt_id="new")
    with pytest.raises(ExportFileError):
        local.load()
    recover_export_set(folder)
    assert (destination_state(folder) == old) == (stop != "published")
    assert local.load().metadata.attempt_id == ("new" if stop == "published" else "old")


def test_legacy_journal_and_invalid_journal(tmp_path):
    folder = tmp_path
    stage = folder / EXPORT_TRANSACTION
    stage.mkdir()
    names = list(EXPORT_FILENAMES.values())
    (folder / names[0]).write_bytes(b"new")
    (stage / "old-0").write_bytes(b"old")
    old = {n: None for n in names}
    old[names[0]] = sha256(b"old").hexdigest()
    new = {n: sha256(b"new").hexdigest() for n in names}
    journal = stage / "journal.json"
    journal.write_text("{}")
    with pytest.raises(ExportFileError):
        recover_export_set(folder)
    with pytest.raises(ExportFileError), export_access(folder):
        pytest.fail("unrecovered transaction")
    journal.write_text(json.dumps(dict(old=old, new=new)))
    marker = stage / "committed"
    marker.write_bytes(b"invalid")
    with pytest.raises(ExportFileError, match="publicatiemarkering"):
        recover_export_set(folder)
    marker.unlink()
    recover_export_set(folder)
    assert (folder / names[0]).read_bytes() == b"old"
    assert not (folder / METADATA_FILENAME).exists()


def test_old_context_without_metadata_fields():
    sources = PlanningCandidateSources(context())
    data = json.loads(encode_sources("session", sources))
    for key in ("metadata", "metadata_status"):
        del data["context"][key]
    assert decode_sources(json.dumps(data), "session") == sources
