"""Explicit local configuration validation and initial provisioning."""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from importlib.resources import files
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .function_classification import FunctionClassifier
from .shift_catalog import ShiftCatalog, load_shift_catalog
from .sportlink_exports import default_export_directory

CLASSIFICATION_REQUIRED = ("Geen geaccepteerde functieclassificatie beschikbaar. "
                           "Activeer een geldig bestand via Ledendiensten → Databronnen.")
CLASSIFICATIONS = "function_classification.csv"
CATALOG_FILES = ("shift_definitions.csv", "shift_week_pattern.csv")


@dataclass(frozen=True)
class ConfigurationRevision:
    kind: str
    directory: str
    digest: str
    loaded_at: datetime
    catalog: ShiftCatalog | None = None
    classification_csv: str | None = None


def provision_classifications(directory):
    text = files("dvk").joinpath("configuration", "function_classification_template.csv").read_text(encoding="utf-8")
    FunctionClassifier.from_text(text)
    path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as staged:
            path = Path(staged.name)
            staged.write(text)
            staged.flush()
            os.fsync(staged.fileno())
        os.link(path, directory / CLASSIFICATIONS)
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def read_configuration(kind, directory=None):
    folder = (default_export_directory() if directory is None else directory).resolve()
    names = CATALOG_FILES if kind == "catalog" else (CLASSIFICATIONS,)
    try:
        original = tuple((folder / name).read_bytes() for name in names)
        if kind == "catalog":
            catalog, text = load_shift_catalog(folder), None
        elif kind == "classifications":
            catalog, text = None, original[0].decode("utf-8-sig")
            FunctionClassifier.from_text(text)
        else:
            raise ValueError("Onbekend configuratiebestand.")
        if original != tuple((folder / name).read_bytes() for name in names):
            raise ValueError("Configuratie is tijdens het lezen gewijzigd.")
    except FileNotFoundError as exc:
        raise ValueError("Configuratiebestand ontbreekt.") from exc
    except (OSError, UnicodeError) as exc:
        raise ValueError("Configuratiebestand is niet leesbaar.") from exc
    digest = sha256(b"".join(sha256(data).digest() for data in original)).hexdigest()
    return ConfigurationRevision(kind, str(folder), digest, datetime.now().astimezone(), catalog, text)
