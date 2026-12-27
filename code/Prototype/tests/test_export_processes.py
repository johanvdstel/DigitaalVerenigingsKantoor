"""Cross-process access to synthetic local exports."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

from dvk.sportlink_exports import ExportFileError, export_access


@pytest.mark.parametrize("writer", [False, True])
def test_directory_sharing_and_process_death(tmp_path, writer):
    folder = tmp_path / "Brön map"
    folder.mkdir()
    child = subprocess.Popen([sys.executable, "-c", """
from pathlib import Path
from dvk.sportlink_exports import export_access
import sys
with export_access(Path(sys.argv[1]), writing=sys.argv[2] == 'True'):
    print('locked', flush=True)
    sys.stdin.read()
""", str(folder), str(writer)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             text=True, cwd=Path(__file__).parents[1])
    try:
        assert child.stdout.readline().strip() == "locked"
        alias = folder.with_name(folder.name.upper()) if os.name == "nt" else folder
        with pytest.raises(ExportFileError, match="andere DVK"):
            with export_access(alias, writing=True):
                pytest.fail("second writer")
        if writer:
            with pytest.raises(ExportFileError, match="andere DVK"):
                with export_access(alias):
                    pytest.fail("read during write")
        else:
            with export_access(alias), export_access(folder):
                assert not list(folder.iterdir())
    finally:
        child.kill()
        child.communicate(timeout=10)
    with export_access(folder, writing=True):
        pass
    assert not list(folder.iterdir())


@pytest.mark.parametrize("stop", [*(f"new-{i}" for i in range(6)), "published", "damaged-backup"])
def test_restart_after_hard_exit(tmp_path, stop):
    from dvk.export_metadata import METADATA_FILENAME
    from dvk.export_set import recover_export_set
    from dvk.sportlink_exports import EXPORT_FILENAMES, EXPORT_TRANSACTION
    from test_candidate_context_v05 import exports

    files = exports()
    old = tmp_path / EXPORT_FILENAMES["leden"]
    old.write_bytes(b"synthetic previous CSV")
    result = subprocess.run([sys.executable, "-c", """
import os, sys
from pathlib import Path
sys.path.insert(0, "tests")
from test_candidate_context_v05 import exports
from dvk import export_set
folder = Path(sys.argv[1])
replace = export_set._replace
def interrupt(source, target):
    replace(source, target)
    if source.name == sys.argv[2]:
        os._exit(47)
export_set._replace = interrupt
export_set.publish_export_set(folder, exports(), confirmed=True,
                              expected_state=export_set.destination_state(folder))
""", str(tmp_path), "new-1" if stop == "damaged-backup" else stop],
                            cwd=Path(__file__).parents[1], timeout=30)
    assert result.returncode == 47
    with pytest.raises(ExportFileError, match="Herstel"), export_access(tmp_path):
        pytest.fail("unfinished set was readable")
    if stop == "damaged-backup":
        (tmp_path / EXPORT_TRANSACTION / "old-0").write_bytes(b"changed")
        with pytest.raises(ExportFileError, match="herstelkopie"):
            recover_export_set(tmp_path)
        assert (tmp_path / EXPORT_TRANSACTION).exists()
        return
    recover_export_set(tmp_path)
    assert (tmp_path / METADATA_FILENAME).exists() == (stop == "published")
    with export_access(tmp_path):
        for key, name in EXPORT_FILENAMES.items():
            path = tmp_path / name
            if stop == "published":
                assert path.read_bytes() == files[key]
            elif path == old:
                assert path.read_bytes() == b"synthetic previous CSV"
            else:
                assert not path.exists()


def test_read_only_directory(tmp_path):
    folder = tmp_path / "readonly"
    folder.mkdir()
    if os.name == "nt":
        # Restrict only this empty synthetic directory, restore inheritance below.
        user = subprocess.check_output(["whoami"], text=True).strip()
        subprocess.run(["icacls", str(folder), "/deny", user + ":(WD,AD)"], check=True)
    else:
        folder.chmod(0o500)
    try:
        with pytest.raises(PermissionError):
            (folder / "probe").touch()
        with export_access(folder):
            assert not list(folder.iterdir())
    finally:
        if os.name == "nt":
            subprocess.run(["icacls", str(folder), "/reset"], check=True)
        else:
            folder.chmod(0o700)


if os.name == "nt":
    def test_junction_and_open_destination(tmp_path):
        from dvk.export_set import destination_state, publish_export_set
        from test_candidate_context_v05 import exports

        folder = tmp_path / "exports"
        folder.mkdir()
        alias = tmp_path / "alias"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(folder)], check=True)
        with export_access(alias):
            with pytest.raises(ExportFileError, match="andere DVK"), export_access(folder, writing=True):
                pytest.fail("junction bypassed lock")
        path = folder / "Teams.csv"
        path.write_bytes(b"synthetic old")
        before = destination_state(folder)
        with path.open("rb"), pytest.raises(ExportFileError, match="Vervanging mislukt"):
            publish_export_set(folder, exports(), confirmed=True, expected_state=before)
        with export_access(folder):
            assert destination_state(folder) == before
