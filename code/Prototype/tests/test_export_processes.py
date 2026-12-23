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
