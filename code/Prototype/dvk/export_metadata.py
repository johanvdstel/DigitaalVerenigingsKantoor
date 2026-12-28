"""Evidence for a published set. Never infer export dates from file or load times."""
from dataclasses import asdict, dataclass
from datetime import date, datetime
from hashlib import sha256
import json
import re
from uuid import uuid4

from .duty_control_presenter import validate_export_bytes
from .no_show import TZ, season_id
from .sportlink_exports import EXPORT_FILENAMES, ExportFileError

METADATA_FILENAME = ".dvk-export-metadata.json"


@dataclass(frozen=True)
class ExportMetadata:
    schema_version: int
    attempt_id: str
    origin: str
    exported_at: datetime | None
    published_at: datetime
    season_id: str | None
    season_start: date | None
    season_end: date | None
    record_counts: dict[str, int]
    sha256: dict[str, str]

    def check(self):
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("Onbekende metadataversie.")
        if self.origin not in ("manual", "rpa") or not isinstance(self.attempt_id, str) or not self.attempt_id.strip():
            raise ValueError("Ongeldige herkomst of poging-ID.")
        for moment in (self.published_at, self.exported_at):
            if moment is not None and (not isinstance(moment, datetime) or moment.utcoffset() is None):
                raise ValueError("Tijdstip zonder geldige tijdzone.")
        if self.published_at is None or (self.exported_at and self.exported_at > self.published_at):
            raise ValueError("Ongeldige volgorde van export en publicatie.")
        if self.origin == "rpa" and (self.exported_at is None or not self.season_id):
            raise ValueError("RPA vereist een exportmoment en bevestigd seizoen.")
        if any(value is not None for value in (self.season_id, self.season_start, self.season_end)):
            start = self.season_start
            if (type(start) is not date or start != date(start.year, 7, 1)
                    or self.season_end != date(start.year + 1, 6, 30)
                    or self.season_id != season_id(start)):
                raise ValueError("Inconsistente seizoensgrenzen.")
            if self.origin == "rpa" and any(
                season_id(t.astimezone(TZ).date()) != self.season_id
                for t in (self.exported_at, self.published_at)
            ):
                raise ValueError("RPA vereist het actuele seizoen.")
        for values in (self.record_counts, self.sha256):
            if not isinstance(values, dict) or values.keys() != EXPORT_FILENAMES.keys():
                raise ValueError("Onvolledige bronmetadata.")
        if any(type(n) is not int or n < 0 for n in self.record_counts.values()):
            raise ValueError("Ongeldig recordaantal.")
        if any(not isinstance(h, str) or not re.fullmatch("[0-9a-f]{64}", h) for h in self.sha256.values()):
            raise ValueError("Ongeldige bronhash.")

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Ongeldige metadata.")
        values = dict(data)
        for key, kind in (("exported_at", datetime), ("published_at", datetime),
                          ("season_start", date), ("season_end", date)):
            if values[key] is not None:
                values[key] = kind.fromisoformat(values[key])
        result = cls(**values)
        result.check()
        return result


def metadata_bytes(validation, *, attempt_id, exported_at, season_id, season_start, season_end):
    if attempt_id is None and validation.profile == "manual":
        attempt_id = uuid4().hex
    metadata = ExportMetadata(1, attempt_id, validation.profile, exported_at, datetime.now(TZ),
                              season_id, season_start, season_end,
                              dict(validation.record_counts), dict(validation.sha256))
    try:
        metadata.check()
    except (ValueError, OverflowError) as exc:
        raise ExportFileError(str(exc)) from exc
    return json.dumps(asdict(metadata), default=lambda v: v.isoformat(), sort_keys=True).encode()


def read_export_metadata(folder, exports=None):
    """Caller holds export_access. Compare loaded text only when supplied."""
    path = folder / METADATA_FILENAME
    try:
        if path.is_symlink():
            return None, "invalid"
        if not path.exists():
            return None, "missing"
        if not path.is_file():
            return None, "invalid"
        metadata = ExportMetadata.from_dict(json.loads(path.read_text(encoding="utf-8")))
        for key, filename in EXPORT_FILENAMES.items():
            raw = (folder / filename).read_bytes()
            if sha256(raw).hexdigest() != metadata.sha256[key]:
                return None, "hash_mismatch"
            text, rows = validate_export_bytes(raw, key, filename, profile=metadata.origin)
            # read_export_text uses universal newlines, including cached Leden at planning start.
            if exports is not None and text.replace("\r\n", "\n").replace("\r", "\n").encode() != exports[key]:
                return None, "source_mismatch"
            if len(rows) != metadata.record_counts[key]:
                return None, "count_mismatch"
        return metadata, "verified"
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return None, "invalid"
