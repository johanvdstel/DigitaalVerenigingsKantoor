"""Isolated packaging of an untagged A4 tree, without an installable release."""
from hashlib import sha256
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
import zipfile

import pytest

from make_i3_sources import make_sources

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parents[1]


def test_a4_trial(tmp_path):
    # Do not share the imported DVK modules with the historical tagged tests.
    subprocess.run([sys.executable, "-B", __file__, str(tmp_path)], check=True)


if __name__ == "__main__":
    tmp_path = Path(sys.argv[1])
    spec = importlib.util.spec_from_file_location("trial", TOOLS / "dvk_distribution.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    source = tmp_path / "synthetic"
    make_sources(source)
    subprocess.run([sys.executable, "-I", "-B", "-c", """
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from dvk.export_contracts import rpa_columns
from dvk.sportlink_exports import EXPORT_FILENAMES
for key,name in EXPORT_FILENAMES.items():
    (Path(sys.argv[2])/name).write_text(";".join(rpa_columns(key)) + chr(10))
""", str(REPO / "code/Prototype"), str(source)], check=True)
    for extra in ("history.json", "Cookies", "sportlink.env", "a3.py", "download.csv"):
        (source / extra).write_text("private-test-marker")
    tree = os.environ.get("DVK_TRIAL_TREE") or builder.git(REPO, "rev-parse", "HEAD^{tree}").decode().strip()
    with pytest.raises(builder.DistributionError):
        builder.release_files(REPO, None)
    archive = builder.build(REPO, TOOLS, source, tmp_path / "out", None, lambda _: True, trial_tree=tree)
    assert archive.with_suffix(".zip.sha256").read_text().split()[0] == builder.checksum(archive)
    with zipfile.ZipFile(archive) as package:
        info = json.loads(package.read("manifest.json"))
        assert info["trial_only"] and info["source_tree"] == tree
        assert info["application_version"] is info["release_commit"] is None
        assert set(package.namelist()) == {"manifest.json", *info["files"]}
        assert builder.APP + "dvk/rpa_worker.py" in info["files"]
        for name, digest in info["files"].items():
            data = package.read(name)
            assert sha256(data).hexdigest() == digest and b"private-test-marker" not in data
            if name.startswith(builder.APP):
                assert builder.runtime_path(name[len(builder.APP):])
                assert not any(part in name.lower() for part in ("a3/", "a3.py", "venv/", "reeks.py", "leden_auto.py"))
            else:
                assert name in (*builder.PACKAGE_FILES, *("sources/" + n for n in (*builder.EXPORTS, *builder.CONFIG)))
        (tmp_path / "manifest.json").write_bytes(package.read("manifest.json"))
        with pytest.raises(builder.DistributionError):
            builder.read_manifest(tmp_path / "manifest.json")
