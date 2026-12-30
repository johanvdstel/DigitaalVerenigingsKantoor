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
    if os.environ.get("SPORTLINK_CLIENT_ID"):
        env["SPORTLINK_CLIENT_ID"] = os.environ["SPORTLINK_CLIENT_ID"]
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


def _owner(ended, folder=None):
    try:
        os.read(0, 1)
    finally:
        ended.set()
        if folder is not None and folder.is_dir():
            try:
                (folder / "cancel.request").touch()
            except OSError:
                pass  # The monitor also observes the event.


def monitor(folder, command, ended, grace=GRACE, *, tree_dir=None):
    request = folder / "cancel.request"
    tree = ProcessTree(tree_dir or folder, command)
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


def continue_planning(folder, ended):
    from .rpa_application import decide
    from .planning_worker import complete
    aid = folder.name
    with state.control():
        if ended.is_set() or (folder / "cancel.request").exists():
            state.finish(state.active(aid), "afgebroken", "OWNER_LOST" if ended.is_set() else "CANCELLED")
            return
    decide(aid, True, supervised=True)
    with state.control():
        item = state.active()
        if not item or item["id"] != aid or item["phase"] != "processing":
            return
        if ended.is_set() or (folder / "cancel.request").exists():
            complete(item, ended.is_set(), False)
            return
        tree_dir = folder / "load"
        tree_dir.mkdir(mode=0o700)
        state.save(item, "processing", stopped=False)
    try:
        _, forced = monitor(folder, [sys.executable, "-m", "dvk.planning_worker", str(folder)],
                            ended, tree_dir=tree_dir)
    except Exception:
        with state.control():
            state.save(state.active(aid), "blocked", code="PROCESS_UNCONFIRMED")
        return
    with state.control():
        item = state.active(aid)
        state.save(item, item["phase"], stopped=True)
        complete(item, ended.is_set(), forced)


def supervise(folder):
    from .rpa_application import receive
    ended = threading.Event()
    threading.Thread(target=_owner, args=(ended, folder), daemon=True).start()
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
        client_id = os.environ.pop("SPORTLINK_CLIENT_ID", None)
        try:
            if not item.get("manual"):
                rc, forced = monitor(folder, [sys.executable, "-m", "dvk.rpa_worker", str(folder)], ended)
        except Exception:
            with state.control():
                state.save(state.active(aid), "blocked", code="PROCESS_UNCONFIRMED")
            return
        with state.control():
            item = state.active(aid)
            state.save(item, "running", stopped=True)
            if item.get("manual"):
                state.save(item, "waiting")
            else:
                receive(item, rc, forced, ended.is_set())
        if item.get("plan") and item["phase"] == "waiting":
            if client_id:
                os.environ["SPORTLINK_CLIENT_ID"] = client_id
            continue_planning(folder, ended)
            return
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
