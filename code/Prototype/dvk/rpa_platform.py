"""Contain an individual worker. Never signal a PID loaded from disk."""
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import time

CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def browser_command(directory):
    # Playwright launches the browser in a separate POSIX session. Preserve
    # its arguments and debugging FDs through exec, registering before exec.
    launcher = directory / "chrome"
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "launch",
               str(directory), str(CHROME)]
    with launcher.open("x") as stream:
        stream.write('#!/bin/sh\nexec ' + shlex.join(command) + ' "$@"\n')
    launcher.chmod(0o700)
    return str(launcher)


def _browser(mode, directory, args):
    group = os.getpgrp()
    if mode == "guard":
        # This sentinel remains INSIDE the group. Even if Chrome has exited
        # and a PID was reused elsewhere, it can only signal its own group.
        if group != os.getsid(0) or group != int(args[0]):
            return
        (directory / "browser.group").write_text(str(group))
        while not (directory / "stop.group").exists():
            time.sleep(.1)
        os.killpg(0, signal.SIGKILL)
    elif mode == "launch" and group == os.getpid() == os.getsid(0):
        watcher = subprocess.Popen([sys.executable, "-B", __file__, "guard", str(directory), str(group)],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, close_fds=True)
        for _ in range(100):
            if watcher.poll() is not None or (directory / "stop.group").exists():
                return
            if (directory / "browser.ready").exists():
                os.execv(args[0], args)
            time.sleep(.05)


def _gone(group):
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return True
    return False


class ProcessTree:
    def __init__(self, directory, command):
        self.directory = directory
        self.job = None
        if os.name == "nt":
            from .rpa_windows import Job
            self.job = Job()
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, start_new_session=os.name != "nt",
                                        creationflags=4 if self.job else 0)  # CREATE_SUSPENDED
        self.browser = None
        try:
            if self.job:
                self.job.attach(self.process)
            self.process.stdin.write(b"G")
            self.process.stdin.close()
        except BaseException:
            self.process.kill()
            self.process.wait()
            if self.job:
                self.job.close()
            raise

    def exited(self):
        if self.job:
            return self.process.poll() is not None
        marker = self.directory / "browser.group"
        if self.browser is None and marker.exists():
            value = marker.read_text()
            if value.isdecimal() and int(value) > 1:
                self.browser = int(value)
                (self.directory / "browser.ready").touch(exist_ok=False)
        # Keep the child unreaped until its group has been terminated.
        return os.waitid(os.P_PID, self.process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None

    def finish(self, timeout=5):
        deadline = time.monotonic() + timeout
        if self.job:
            try:
                self.job.terminate()
                self.process.wait(timeout=timeout)
                while self.job.active():
                    if time.monotonic() >= deadline:
                        return False
                    time.sleep(.05)
                return True
            finally:
                self.job.close()
        (self.directory / "stop.group").touch()
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        self.process.wait(timeout=timeout)
        while not _gone(self.process.pid) or (self.browser and not _gone(self.browser)):
            if time.monotonic() >= deadline:
                return False
            time.sleep(.05)
        return True


if __name__ == "__main__":
    _browser(sys.argv[1], Path(sys.argv[2]), sys.argv[3:])
