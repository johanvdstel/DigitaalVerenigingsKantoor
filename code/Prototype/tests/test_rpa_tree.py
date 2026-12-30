"""Real, isolated child processes. No browser or user data."""
import os
import subprocess
import sys
import time

from dvk import rpa_platform as platform


def test_blocked_worker_and_detached_browser(tmp_path, monkeypatch):
    guest = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(40)"])
    try:
        if os.name != "nt":
            monkeypatch.setattr(platform, "CHROME", sys.executable)
            executable = platform.browser_command(tmp_path)
        else:
            executable = sys.executable
        child = f"from pathlib import Path; import time; Path({str(tmp_path / 'ready')!r}).touch(); time.sleep(40)"
        worker = f"""import subprocess, sys, os, time
assert sys.stdin.buffer.read(1)==b'G'
subprocess.Popen([{executable!r},'-c',{child!r}],start_new_session=os.name!='nt')
time.sleep(40)"""
        tree = platform.ProcessTree(tmp_path, [sys.executable, "-c", worker])
        try:
            deadline = time.monotonic() + 10
            while not (tmp_path / 'ready').exists():
                assert not tree.exited() and time.monotonic() < deadline
                time.sleep(.05)
        finally:
            assert tree.finish()
        assert guest.poll() is None
    finally:
        guest.kill()
        guest.wait()


def test_owner_pipe_lost_during_blocked_worker(tmp_path):
    # A synthetic server owns the supervisor's write handle and dies abruptly.
    worker = """import sys,time
assert sys.stdin.buffer.read(1)==b'G'
time.sleep(40)"""
    supervisor = f"""import threading
from pathlib import Path
from dvk.rpa_process import _owner, monitor
end=threading.Event()
threading.Thread(target=_owner,args=(end,),daemon=True).start()
folder=Path({str(tmp_path)!r})
rc,forced=monitor(folder,[{sys.executable!r},'-c',{worker!r}],end,.3)
assert forced and rc
(folder/'finished').touch()"""
    owner = f"""import os,subprocess,sys
p=subprocess.Popen([sys.executable,'-c',{supervisor!r}],stdin=subprocess.PIPE,
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
os._exit(0)"""
    subprocess.run([sys.executable, "-c", owner], check=True)
    deadline = time.monotonic() + 15
    while not (tmp_path / "finished").exists():
        assert time.monotonic() < deadline
        time.sleep(.1)
    assert (tmp_path / "cancel.request").exists()


def test_cooperative_cancel_before_force(tmp_path):
    import threading
    from dvk.rpa_process import monitor
    (tmp_path / "cancel.request").touch()
    worker = f"""import sys
from pathlib import Path
assert sys.stdin.buffer.read(1)==b'G'
assert Path({str(tmp_path)!r},'cancel.request').exists()"""
    assert monitor(tmp_path, [sys.executable, "-c", worker], threading.Event()) == (0, False)
