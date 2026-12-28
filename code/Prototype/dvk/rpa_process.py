"""One short-lived supervisor per attempt. Its stdin is the server lifetime pipe."""
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

from . import rpa_state as state
from .rpa_platform import ProcessTree

GRACE = 15
VERIFY = 5


def start_supervisor(folder):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("SPORTLINK_", "PWDEBUG", "DEBUG", "PLAYWRIGHT_"))}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    process = subprocess.Popen([sys.executable, "-m", "dvk.rpa_process", str(folder)],
                               stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, env=env, cwd=Path(__file__).resolve().parents[1],
                               start_new_session=os.name != "nt")
    # Keep only the server-side write end alive, including across Streamlit reruns.
    def reap():
        process.wait()
        process.stdin.close()

    threading.Thread(target=reap, daemon=True).start()


def _owner(ended):
    try:
        os.read(0, 1)
    finally:
        ended.set()


def monitor(folder, command, ended, grace=GRACE):
    request = folder / "cancel.request"
    tree = ProcessTree(folder, command)
    deadline = None
    forced = False
    try:
        while not tree.exited():
            if ended.is_set() and not request.exists():
                request.touch()
            if request.exists():
                if deadline is None:
                    deadline = time.monotonic() + grace
                if time.monotonic() >= deadline:
                    forced = True
                    break
            time.sleep(.1)
    finally:
        if not tree.finish(VERIFY):
            raise RuntimeError("PROCESS_UNCONFIRMED")
    return tree.process.returncode, forced


def supervise(folder):
    from .rpa_application import receive
    ended = threading.Event()
    threading.Thread(target=_owner, args=(ended,), daemon=True).start()
    aid = folder.name
    with state.lock(state.base() / "supervisor.lock", 3):
        with state.control():
            item = state.active(aid)
            if item["phase"] != "starting" or folder != state.attempt_path(aid):
                return
            state.save(item, "running")
        tmp = folder / "tmp"
        tmp.mkdir(mode=0o700)
        os.environ.update(TEMP=str(tmp), TMPDIR=str(tmp), TMP=str(tmp))
        try:
            rc, forced = monitor(folder, [sys.executable, "-m", "dvk.rpa_worker", str(folder)], ended)
        except Exception:
            with state.control():
                state.save(state.active(aid), "blocked", code="PROCESS_UNCONFIRMED")
            return
        with state.control():
            item = state.active(aid)
            state.save(item, "running", stopped=True)
            receive(item, rc, forced, ended.is_set())
        while item["phase"] == "waiting":
            ended.wait(.5)
            with state.control():
                item = state.active()
                if not item or item["id"] != aid:
                    break
                if ended.is_set() and item["phase"] == "waiting":
                    state.finish(item, "afgebroken", "OWNER_LOST")
                    break


if __name__ == "__main__":
    supervise(Path(sys.argv[1]))
