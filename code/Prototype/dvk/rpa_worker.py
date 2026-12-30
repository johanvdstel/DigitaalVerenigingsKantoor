"""One gated worker. No publishing or UI code here."""
import os
from pathlib import Path
import sys
from .rpa_state import write, now
from .rpa_export import run_export_attempt, ExportAttempt


def run(folder):
    def report(event):
        write(folder / "status.json", dict(event, updated=now()))

    attempt = ExportAttempt(folder.name, folder / "work")
    options = {}
    if os.name != "nt":
        from .rpa_platform import browser_command
        options["chrome_executable"] = browser_command(folder)
    result = run_export_attempt(attempt, progress=report,
                                cancel_requested=lambda: (folder / "cancel.request").exists(), **options)
    write(folder / "result.json", result.to_dict())


if __name__ == "__main__":
    if sys.stdin.buffer.read(1) != b"G":
        sys.exit(1)
    run(Path(sys.argv[1]))
