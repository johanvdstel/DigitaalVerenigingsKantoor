"""Install tests use the real tagged runtime and synthetic source files only."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock
import importlib.util
import json
import shutil
import zipfile

import pytest

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parents[1]
SPEC = importlib.util.spec_from_file_location("dvk_distribution", TOOLS / "dvk_distribution.py")
dvk = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dvk)
# Historical tag is bound only inside the I3 regression fixture.
dvk.VERSION = "v0.5.0"
dvk.RELEASE = "e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f"


HEADERS = {
    "Leden.csv": "Rel. code;Naam;Geb.dat.;Lidstatus;Lidsoort;Status lidmaatschap\n",
    "Functies.csv": "Rel. code;Functie\n",
    "Commissies.csv": "Rel. code;Commissie;Functie\n",
    "Teams.csv": "Rel. code;Team;Teamsoort;Teamrol;Spelend lid;Speeldag\n",
    "Overzicht per periode.csv": "Relatiecode;Verplichte punten;Gecorrigeerde punten;Voldaan;Nog ingedeeld;Niet ingedeeld\n",
}


@pytest.fixture
def source(tmp_path):
    folder = tmp_path / "synthetic exports"
    folder.mkdir()
    for name, header in HEADERS.items():
        (folder / name).write_text(header)
    configs = REPO / "code/Prototype/dvk/configuration"
    for name in dvk.CONFIG:
        original = "function_classification_template.csv" if name == "function_classification.csv" else name
        shutil.copyfile(configs / original, folder / name)
    return folder


def build(source, output, version=dvk.VERSION, confirm=lambda entries: True):
    return dvk.build(REPO, TOOLS, source, output, version, confirm)


@pytest.fixture
def package(source, tmp_path):
    archive = build(source, tmp_path / "out")
    target = tmp_path / "uitgepakt pakket"
    with zipfile.ZipFile(archive) as zipped:
        zipped.extractall(target)
    return target


def test_release_is_taken_from_tag():
    files = dvk.release_files(REPO, dvk.VERSION)
    assert files[dvk.APP + "streamlit_app.py"] == dvk.git(
        REPO, "show", f"{dvk.RELEASE}:code/Prototype/streamlit_app.py")
    assert not any("/tests/" in name or ".git" in name for name in files)
    with pytest.raises(dvk.DistributionError, match="tag"):
        dvk.release_files(REPO, "main")


def test_allowlist_manifest_dates_and_checksum(source, tmp_path):
    (source / dvk.HISTORY).write_text(HEADERS[dvk.EXPORTS[-1]])
    for name in ("dvk_v05.sqlite", "dvk_v05.sqlite-wal", "sportlink.env", "settings.json", ".env", "debug.log"):
        (source / name).write_text("synthetic sentinel")
    dates = {"Leden.csv": {"date": "2026-12-01", "origin": "synthetisch bewijs"}}
    archive = dvk.build(REPO, TOOLS, source, tmp_path / "out", dvk.VERSION, lambda x: True, dates)
    with zipfile.ZipFile(archive) as zipped:
        manifest = json.loads(zipped.read("manifest.json"))
        assert set(zipped.namelist()) == {"manifest.json", *manifest["files"]}
        assert {f for f in zipped.namelist() if f.startswith("sources/")} == {
            f"sources/{name}" for name in (*dvk.EXPORTS, *dvk.CONFIG, dvk.HISTORY)
        }
        assert manifest["release_commit"] == dvk.RELEASE
        assert manifest["export_dates"]["Leden.csv"] == dates["Leden.csv"]
        assert manifest["export_dates"]["Teams.csv"]["date"] is None
        for path, digest in manifest["files"].items():
            assert sha256(zipped.read(path)).hexdigest() == digest
        assert zipped.getinfo("Install-DVK.command").external_attr >> 16 & 0o100
    assert archive.with_suffix(".zip.sha256").read_text().split()[0] == dvk.checksum(archive)


def test_missing_sources_cancel_and_numbering(source, tmp_path):
    out = tmp_path / "output"
    assert build(source, out, confirm=lambda selected: False) is None
    assert not out.exists()
    first = build(source, out)
    prior = first.read_bytes()
    second = build(source, out)
    assert first != second and first.read_bytes() == prior
    assert first.name.endswith("-001.zip") and second.name.endswith("-002.zip")
    with zipfile.ZipFile(first) as zipped:
        assert f"sources/{dvk.HISTORY}" not in zipped.namelist()
    (source / "Leden.csv").unlink()
    with pytest.raises(dvk.DistributionError, match="Leden.csv"):
        build(source, out)
    assert len(list(out.glob("*.zip"))) == 2


@pytest.mark.parametrize("filename,reason", [
    ("function_classification.csv", "functieclassificatie"),
    ("shift_week_pattern.csv", "dienstencatalogus"),
    ("Teams.csv", "CSV onleesbaar of ongeldig"),
])
def test_bad_files_never_make_a_package(source, tmp_path, filename, reason):
    (source / filename).write_text("ongeldig")
    out = tmp_path / "out"
    with pytest.raises(dvk.DistributionError, match=reason):
        build(source, out)
    assert not list(out.glob("*.zip"))


@pytest.mark.parametrize("fault", ["bytes", "extra", "traversal"])
def test_verify_rejects_tampering(package, fault):
    if fault == "bytes":
        (package / "sources/Leden.csv").write_text("gewijzigd")
    elif fault == "extra":
        (package / "sportlink.env").write_text("synthetic sentinel")
    else:
        path = package / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["files"]["../escape"] = "0"*64
        path.write_text(json.dumps(manifest))
    with pytest.raises(dvk.DistributionError):
        dvk.verify_package(package)


def test_install_and_reinstall_preserve_database_and_sources(package, tmp_path, monkeypatch, capsys):
    install_runtime = Mock()
    monkeypatch.setattr(dvk, "install_runtime", install_runtime)
    home = tmp_path / "Home afwijkende naam"
    home.mkdir()
    dvk.install(package, home, "x86_64")
    app, runtime, data, launcher = dvk.locations(home)
    assert install_runtime.call_args.args[:3] == (runtime, package / "runtime-x86_64.txt", "x86_64")
    assert (app / "code/Prototype/streamlit_app.py").is_file()
    assert (launcher / "Start-DVK.command").stat().st_mode & 0o100
    db = app / "code/Prototype/dvk_v05.sqlite"
    assert not db.exists()
    db.write_bytes(b"synthetic database sentinel")
    (data / "Sportlink-Exports/Leden.csv").write_text("lokaal gewijzigd")
    settings = home / ".config/dvk/settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"sportlink_export_directory": str(data / "Sportlink-Exports")}))
    dvk.install(package, home, "x86_64")
    assert db.read_bytes() == b"synthetic database sentinel"
    assert (data / "Sportlink-Exports/Leden.csv").read_text() == "lokaal gewijzigd"
    assert "Bestaand afwijkend bestand behouden: Leden.csv" in capsys.readouterr().out
    settings.write_text(json.dumps({"sportlink_export_directory": str(home / "andere map")}))
    with pytest.raises(dvk.DistributionError, match="exportmap"):
        dvk.install(package, home, "x86_64")
    assert "andere map" in settings.read_text()


@pytest.mark.parametrize("phase", ["Pip voorbereiden", "Runtime-afhankelijkheden installeren"])
def test_failed_install_keeps_ownership_and_retry_rebuilds(package, tmp_path, monkeypatch, phase):
    home = tmp_path / "user"
    home.mkdir()
    app, runtime, data, launcher = dvk.locations(home)

    def interrupted(log, name, *_):
        if name == phase:
            dvk.fail("synthetische onderbreking")

    monkeypatch.setattr(dvk, "runtime_stage", interrupted)
    with pytest.raises(dvk.DistributionError, match="synthetische onderbreking"):
        dvk.install(package, home, "arm64")
    assert not app.exists() and not data.exists()
    journal = launcher / ".install-runtime.json"
    assert json.loads(journal.read_text())["status"] == "installing"
    (runtime / "partial").touch()
    successful = Mock()
    monkeypatch.setattr(dvk, "runtime_stage", successful)
    dvk.install(package, home, "arm64")
    assert json.loads(journal.read_text())["status"] == "ready"
    assert not (runtime / "partial").exists()
    assert app.is_dir()
    names = [call.args[1] for call in successful.call_args_list]
    assert names.index("Runtime-afhankelijkheden downloaden") < names.index("Runtime-afhankelijkheden installeren")
    assert "Import PIL.Image controleren" in names


@pytest.mark.parametrize("own", [False, True])
def test_busy_port_does_not_replace_other_process(package, tmp_path, monkeypatch, own):
    monkeypatch.setattr(dvk, "install_runtime", Mock())
    home = tmp_path / "user"
    home.mkdir()
    dvk.install(package, home, "arm64")
    _, _, _, launcher = dvk.locations(home)
    (launcher / ".dvk-server.json").write_text("123")
    monkeypatch.setattr(dvk, "port_busy", lambda port: True)
    monkeypatch.setattr(dvk, "own_listener", lambda *a: own)
    monkeypatch.setattr(dvk, "is_healthy", lambda url: True)
    open_browser = Mock()
    start_process = Mock()
    monkeypatch.setattr(dvk.subprocess, "run", open_browser)
    monkeypatch.setattr(dvk.subprocess, "Popen", start_process)
    if own:
        dvk.start(home)
        assert open_browser.call_args.args[0][-1] == "http://127.0.0.1:8765"
    else:
        with pytest.raises(dvk.DistributionError, match="andere"):
            dvk.start(home)
        open_browser.assert_not_called()
    start_process.assert_not_called()


def test_start_binds_localhost_and_waits_for_health(package, tmp_path, monkeypatch):
    monkeypatch.setattr(dvk, "install_runtime", Mock())
    monkeypatch.setenv("SPORTLINK_CLIENT_ID", "synthetic sentinel")
    home = tmp_path / "user"
    home.mkdir()
    dvk.install(package, home, "arm64")
    monkeypatch.setattr(dvk, "port_busy", lambda port: False)
    monkeypatch.setattr(dvk, "own_listener", lambda *a: True)
    health = Mock(side_effect=[False, True])
    monkeypatch.setattr(dvk, "is_healthy", health)
    monkeypatch.setattr(dvk.time, "sleep", Mock())
    process = Mock(pid=123)
    process.poll.return_value = None
    process.wait.return_value = 0
    start_process = Mock(return_value=process)
    monkeypatch.setattr(dvk.subprocess, "Popen", start_process)
    open_browser = Mock(side_effect=lambda *a, **k: health.call_count == 2 or pytest.fail("opened too early"))
    monkeypatch.setattr(dvk.subprocess, "run", open_browser)
    dvk.start(home)
    args = start_process.call_args.args[0]
    app, _, _, launcher = dvk.locations(home)
    assert args[3:] == [str(launcher / "dvk_distribution.py"), "serve",
                        str(app / "code/Prototype/streamlit_app.py"), "8765"]
    assert "SPORTLINK_CLIENT_ID" not in start_process.call_args.kwargs["env"]


def test_listener_uses_numeric_address_and_validates_process_identity(monkeypatch, tmp_path):
    entry = tmp_path / "synthetic path" / "streamlit_app.py"
    helper = tmp_path / "dvk_distribution.py"
    run = Mock(side_effect=[
        dvk.subprocess.CompletedProcess([], 0, stdout=f"python -I -B {helper} serve {entry} 8765"),
        dvk.subprocess.CompletedProcess([], 0, stdout="p123\nf6\nn127.0.0.1:8765\n"),
    ])
    monkeypatch.setattr(dvk.subprocess, "run", run)
    assert dvk.own_listener(123, helper, entry, 8765)
    assert "-nP" in run.call_args.args[0]


@pytest.mark.parametrize("kind", ["installer1", "unknown", "symlink", "wrong-identity"])
def test_unrecognized_environment_is_preserved(package, tmp_path, monkeypatch, kind):
    home = tmp_path / "user"
    home.mkdir()
    _, runtime, _, launcher = dvk.locations(home)
    runtime.parent.mkdir()
    if kind == "symlink":
        foreign = tmp_path / "foreign"
        foreign.mkdir()
        runtime.symlink_to(foreign, target_is_directory=True)
    else:
        runtime.mkdir(mode=0o700)
    sentinel = runtime / "pyvenv.cfg"
    sentinel.write_text("synthetic")
    if kind == "installer1":
        (runtime / ".dvk-runtime.json").write_text("{}")
    if kind == "wrong-identity":
        launcher.mkdir(mode=0o700)
        (runtime / ".dvk-owner").write_text("foreign")
        (launcher / ".install-runtime.json").write_text('{"identity":[0,0]}')
    run = Mock()
    monkeypatch.setattr(dvk, "runtime_stage", run)
    with pytest.raises(dvk.DistributionError, match="map is behouden"):
        dvk.install(package, home, "arm64")
    assert sentinel.read_text() == "synthetic"
    run.assert_not_called()


def test_child_retains_install_lock_after_parent_is_killed(package, tmp_path):
    import signal
    import subprocess
    import sys

    home = tmp_path / "user"
    home.mkdir()
    _, runtime, _, launcher = dvk.locations(home)
    started, release = tmp_path / "started", tmp_path / "release"
    script = """
import sys
from pathlib import Path
import dvk_distribution as dvk
dvk.VERSION = "v0.5.0"
dvk.RELEASE = "e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f"

real_stage = dvk.runtime_stage
def stage(log, phase, command, fd, env):
    if phase == "Runtime-afhankelijkheden installeren":
        child = 'import os,sys,time; from pathlib import Path; Path(sys.argv[1]).touch(); deadline=time.monotonic()+15; exec("while not Path(sys.argv[2]).exists() and time.monotonic()<deadline: time.sleep(.02)")'
        real_stage(log, phase, [sys.executable, "-c", child, sys.argv[3], sys.argv[4]], fd, env)
dvk.runtime_stage = stage
with (Path(sys.argv[2]) / "attempt.log").open("w") as log:
    dvk.install(Path(sys.argv[1]), Path(sys.argv[2]), "arm64", log)
"""
    with subprocess.Popen([sys.executable, "-B", "-c", script, str(package), str(home),
                           str(started), str(release)], cwd=TOOLS, stdout=subprocess.DEVNULL) as parent:
        try:
            for _ in range(250):
                if started.exists():
                    break
                dvk.time.sleep(0.02)
            assert started.exists()
            parent.send_signal(signal.SIGKILL)
            assert parent.wait(timeout=5) == -signal.SIGKILL
            assert runtime.is_dir()
            assert "installeren" in (home / "attempt.log").read_text()
            with pytest.raises(dvk.DistributionError, match="andere DVK-handeling"):
                with dvk.lock(launcher / ".install.lock"):
                    pytest.fail("child still owns the lock")
        finally:
            release.touch()
            if parent.poll() is None:
                parent.kill()
    for _ in range(250):
        try:
            with dvk.lock(launcher / ".install.lock"):
                break
        except dvk.DistributionError:
            dvk.time.sleep(0.02)
    else:
        pytest.fail("child did not release its lock")
    from unittest.mock import patch
    with patch.object(dvk, "runtime_stage"):
        dvk.install(package, home, "arm64")
    assert json.loads((launcher / ".install-runtime.json").read_text())["status"] == "ready"


def test_failed_stage_logs_category_and_excludes_private_output(tmp_path):
    import sys

    log_path = tmp_path / "attempt.log"
    with log_path.open("w") as log, dvk.lock(tmp_path / "lock") as fd:
        with pytest.raises(dvk.DistributionError, match="TLS-certificaatcontrole"):
            dvk.runtime_stage(log, "Downloaden", [sys.executable, "-c",
                "import sys; sys.exit('certificate verify failed secret@example.invalid /Users/Private')"],
                fd, {})
    result = log_path.read_text()
    assert "Downloaden…" in result and "exitstatus 1" in result
    assert "secret@" not in result and "/Users/Private" not in result


@pytest.mark.parametrize("synthetic_value", [None, "0.0.0"])
def test_package_version_check_rejects_missing_or_wrong_version(tmp_path, synthetic_value):
    import sys

    lock = tmp_path / "runtime.txt"
    names = ["pip", *(f"dvk-synthetic-{i}" for i in range(34))]
    lock.write_text("".join(f"{name}=={synthetic_value or '1'} --hash=sha256:{'0'*64}\n"
                            for name in names))
    if synthetic_value is None:
        from importlib.metadata import version
        lock.write_text(lock.read_text().replace("pip==1 ", f"pip=={version('pip')} ", 1))
    with dvk.lock(tmp_path / "lock") as fd:
        with pytest.raises(dvk.DistributionError, match="Pakketversies controleren mislukt"):
            dvk.verify_runtime([sys.executable, "-I", "-B"], lock, fd, {}, None)


def test_failed_import_cannot_complete_install(package, tmp_path, monkeypatch):
    home = tmp_path / "user"
    home.mkdir()

    def fail_import(log, phase, *_):
        if phase == "Import pyarrow controleren":
            dvk.fail("synthetische importfout")

    monkeypatch.setattr(dvk, "runtime_stage", fail_import)
    with pytest.raises(dvk.DistributionError, match="importfout"):
        dvk.install(package, home, "x86_64")
    journal = home / "DVK/.install-runtime.json"
    assert json.loads(journal.read_text())["status"] == "installing"


@pytest.mark.parametrize("answer,accepted", [("JA", True), ("ja", True), (" Ja ", True),
                                             ("", False), ("nee", False), ("jawel", False)])
def test_builder_requires_explicit_confirmation(tmp_path, monkeypatch, answer, accepted):
    answers = iter([dvk.VERSION, str(tmp_path), answer])
    monkeypatch.setattr("builtins.input", lambda _: next(answers, ""))
    outcome = []
    monkeypatch.setattr(dvk, "build", lambda repo, tools, source, out, version, confirm, dates:
                        outcome.append(confirm([])))
    dvk.build_interactive(tmp_path, TOOLS)
    assert outcome == [accepted]


def test_log_remains_when_python_is_missing(tmp_path):
    import os
    import subprocess
    import sys

    if sys.platform != "darwin":
        pytest.skip("the Finder wrapper uses macOS stat")
    home = tmp_path / "user"
    home.mkdir()
    wrapper = tmp_path / "Install-DVK.command"
    source = (TOOLS / wrapper.name).read_text()
    for location in ("/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13",
                     "/opt/homebrew/bin/python3.13", "/usr/local/bin/python3.13"):
        source = source.replace(location, str(tmp_path / "unavailable" / Path(location).name))
    wrapper.write_text(source)
    result = subprocess.run(["/bin/bash", str(wrapper)], env={**os.environ, "HOME": str(home)},
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert "Python 3.13 ontbreekt of start niet" in result.stderr
    [log] = list((home / "Library/Logs/DVK/Installatie").iterdir())
    assert log.stat().st_mode & 0o777 == 0o600
    assert "Python 3.13 ontbreekt of start niet" in log.read_text()
    assert "Installatielogboek" in result.stdout


def test_serve_configuration_and_exact_audit_scope(tmp_path):
    import subprocess
    import sys

    home = tmp_path / "user"
    helper = TOOLS / "dvk_distribution.py"
    report = r"""
import importlib.util, pathlib, subprocess, sys, types
helper, home, tagged = map(pathlib.Path, sys.argv[1:])
def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
dvk = load(helper)
app, _, _, _ = dvk.locations(home)
entry = app / "code/Prototype/streamlit_app.py"
entry.parent.mkdir(parents=True)
fake_git = home / "git"
trace = home / "git calls"
fake_git.write_text('#!/bin/sh\n' + 'echo called >> "$TRACE"\nexit 1\n')
fake_git.chmod(0o700)
import os
os.environ["TRACE"] = str(trace)
os.environ["PATH"] = str(home) + os.pathsep + os.environ["PATH"]
cli = types.ModuleType("streamlit.web.cli")
sys.modules["streamlit.web.cli"] = cli
def page():
    assert sys.argv[sys.argv.index("--server.address") + 1] == "127.0.0.1"
    assert sys.argv[sys.argv.index("--browser.gatherUsageStats") + 1] == "false"
    version = load(tagged)
    for _ in range(2):
        assert version.active_application_version(entry) == "Actieve codeversie: versie-informatie niet beschikbaar"
    assert not trace.exists()
    assert subprocess.run(["git", "-C", str(entry.parent), "--version"]).returncode == 1
    assert trace.read_text() == "called\n"
    subprocess.run([sys.executable, "-c", "pass"], check=True)
cli.main = page
dvk.serve(home, entry, 8765)
"""
    tagged = tmp_path / "application_version.py"
    tagged.write_bytes(dvk.git(REPO, "show", f"{dvk.RELEASE}:code/Prototype/dvk/application_version.py"))
    subprocess.run([sys.executable, "-I", "-B", "-c", report, str(helper), str(home), str(tagged)],
                   check=True)


@pytest.fixture
def installer_2_home(package, tmp_path, monkeypatch):
    home = tmp_path / "user"
    home.mkdir()
    monkeypatch.setattr(dvk, "install_runtime", Mock())
    dvk.install(package, home, "x86_64")
    app, _, data, launcher = dvk.locations(home)
    receipt = app / "manifest.json"
    manifest = json.loads(receipt.read_text())
    manifest["installer_version"] = 2
    for name in dvk.INSTALLER_2_LAUNCHERS:
        original = dvk.git(REPO, "show", f"0c84854ebbb640cef3a30eabb5e8703032c54dda:install/macos/{name}")
        assert sha256(original).hexdigest() == dvk.INSTALLER_2_LAUNCHERS[name]
        (launcher / name).write_bytes(original)
        manifest["files"][name] = dvk.INSTALLER_2_LAUNCHERS[name]
    receipt.write_text(json.dumps(manifest))
    settings = home / ".config/dvk/settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"sportlink_export_directory": str(data / "Sportlink-Exports")}))
    preserved = {
        app / "code/Prototype/dvk_v05.sqlite": b"synthetic database",
        data / "Sportlink-Exports/Leden.csv": b"synthetic changed source",
        data / "Config/sportlink.env": b"SPORTLINK_CLIENT_ID=synthetic-test-sentinel",
        settings: settings.read_bytes(),
        receipt: receipt.read_bytes(),
        launcher / "Start-DVK.command": (launcher / "Start-DVK.command").read_bytes(),
    }
    for file, content in preserved.items():
        file.write_bytes(content)
    return home, launcher, preserved


def test_installer_2_upgrade_is_atomic_and_repeatable(package, installer_2_home, monkeypatch):
    home, launcher, preserved = installer_2_home
    helper = launcher / "dvk_distribution.py"
    real_replace = dvk.os.replace

    def interrupt(source, dest):
        if dest == helper:
            raise OSError("synthetic interrupt just before commit")
        real_replace(source, dest)

    with monkeypatch.context() as patch:
        patch.setattr(dvk.os, "replace", interrupt)
        with pytest.raises(OSError, match="interrupt"):
            dvk.install(package, home, "x86_64")
    assert dvk.checksum(helper) == dvk.INSTALLER_2_LAUNCHERS[helper.name]
    assert (launcher / dvk.UPGRADE_MANIFEST).is_file()
    dvk.install(package, home, "x86_64")
    dvk.install(package, home, "x86_64")
    assert dvk.checksum(helper) == dvk.checksum(package / helper.name)
    assert dvk.install_runtime.call_args.kwargs["require_ready"]
    assert all(file.read_bytes() == content for file, content in preserved.items())
    assert dvk.read_manifest(launcher / dvk.UPGRADE_MANIFEST)["installer_version"] == 3


@pytest.mark.parametrize("name", ["Start-DVK.command", "dvk_distribution.py", ".launcher-manifest.json"])
def test_installer_2_upgrade_refuses_unknown_distribution_files(package, installer_2_home, name):
    home, launcher, _ = installer_2_home
    foreign = launcher / name
    foreign.write_text("synthetic foreign content")
    with pytest.raises(dvk.DistributionError):
        dvk.install(package, home, "x86_64")
    assert foreign.read_text() == "synthetic foreign content"


def test_installer_2_upgrade_refuses_running_server(package, installer_2_home, monkeypatch):
    home, launcher, _ = installer_2_home
    (launcher / ".dvk-server.json").write_text("123")
    verify = Mock(return_value=True)
    monkeypatch.setattr(dvk, "listener_matches", verify)
    with pytest.raises(dvk.DistributionError, match="Stop DVK"):
        dvk.install(package, home, "x86_64")
    assert not (launcher / dvk.UPGRADE_MANIFEST).exists()

    assert verify.call_args.args[0] == 123
    assert verify.call_args.args[1][:3] == ["-m", "streamlit", "run"]
