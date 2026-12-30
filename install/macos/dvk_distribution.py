"""Private packaging and installation of the immutable DVK release."""
from contextlib import contextmanager
from datetime import date, datetime, timezone
from fcntl import LOCK_EX, LOCK_NB, flock
from hashlib import file_digest
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import ProxyHandler, build_opener
import csv
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import re
import uuid
import zipfile

VERSION = RELEASE = None  # Set together only for an approved release.
INSTALLER = 3
# Installer 3 reuses the ownership journal format with A4-specific runtime locks.
RUNTIME_JOURNAL_VERSION = 2
INSTALLER_2_LAUNCHERS = {
    "Start-DVK.command": "32bdf3489eca9e34a31a2e57800460bf17f9e62b06c1d71e84b68051d63bfb63",
    "dvk_distribution.py": "5e0ca8a5dacb39082a59b075caab607ddaad3494ff1c9b8f7b957eb82a36a975",
}
UPGRADE_MANIFEST = ".launcher-manifest.json"
ARCHITECTURES = ("arm64", "x86_64")
APP = "app/code/Prototype/"
EXPORTS = ("Leden.csv", "Functies.csv", "Commissies.csv", "Teams.csv", "Overzicht per periode.csv")
CONFIG = ("shift_definitions.csv", "shift_week_pattern.csv", "function_classification.csv")
HISTORY = "Overzicht per periode vorig seizoen.csv"
WRAPPERS = ("Install-DVK.command", "Start-DVK.command", "dvk_distribution.py")
DOCS = ("A4-distributie.md",)
PACKAGE_FILES = (*WRAPPERS, *DOCS, "Gebruikershandleiding-ledendiensten.md",
                 *(f"runtime-{arch}.txt" for arch in ARCHITECTURES))
PORT = 8765


class DistributionError(Exception):
    pass


def fail(message):
    raise DistributionError(message)


def checksum(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def regular(path):
    return not path.is_symlink() and path.is_file()


def git(repository, *arguments):
    return subprocess.check_output(["git", "-C", str(repository), *arguments], stderr=subprocess.DEVNULL)


def runtime_path(name):
    if name in ("streamlit_app.py", "pyproject.toml", "dvk/planner_dashboard.css"):
        return True
    path = PurePosixPath(name)
    return (path.parts[0] == "dvk" and path.suffix == ".py"
            or path.parent.as_posix() == "dvk/configuration" and path.suffix == ".csv")


def release_files(repository, version):
    if not RELEASE or not VERSION or version != VERSION or git(repository, "rev-parse", f"refs/tags/{version}^{{commit}}").decode().strip() != RELEASE:
        fail("Kies de gecontroleerde tag met de vastgelegde releasecommit.")
    return application_files(repository, RELEASE)


def application_files(repository, revision):
    directory = "code/Prototype/"
    paths = git(repository, "ls-tree", "-r", "-z", revision, "--", directory).decode().split("\0")
    selected = {}
    for entry in filter(None, paths):
        metadata, name = entry.split("\t", 1)
        if runtime_path(name.removeprefix(directory)):
            if not metadata.startswith(("100644 blob ", "100755 blob ")):
                fail("De release bevat een onverwacht bestandstype.")
            selected[f"app/{name}"] = git(repository, "show", f"{revision}:{name}")
    if f"{APP}streamlit_app.py" not in selected or f"{APP}dvk/planner_dashboard.css" not in selected:
        fail("De gekozen release heeft geen complete applicatie.")
    return selected


def select_sources(folder):
    for name in (*EXPORTS, *CONFIG):
        if not regular(folder / name):
            fail(f"Verplicht bestand ontbreekt of is geen regulier bestand: {name}.")
    optional = folder / HISTORY
    if optional.exists() or optional.is_symlink():
        if not regular(optional):
            fail(f"Geen regulier bestand: {HISTORY}.")
        return (*EXPORTS, *CONFIG, HISTORY)
    return (*EXPORTS, *CONFIG)


def validate_sources(folder, app):
    # Load existing validators from the immutable runtime, without importing Streamlit.
    sys.path.insert(0, str(app))
    try:
        from dvk.planning_configuration import read_configuration
        from dvk.real_data_import import SportlinkRealDataAdapter
        from dvk.sportlink_exports import EXPORT_FILENAMES
        for kind, label in (("catalog", "dienstencatalogus"), ("classifications", "functieclassificatie")):
            try:
                read_configuration(kind, folder)
            except (OSError, ValueError):
                fail(f"Ongeldige of onleesbare {label}. Controleer het externe CKC-bestand.")
        for dataset, filename in (*EXPORT_FILENAMES.items(), ("vrijwilligers_periode", HISTORY)):
            path = folder / filename
            if path.exists():
                try:
                    rows = SportlinkRealDataAdapter.read_rows_text(
                        path.read_text(encoding="utf-8-sig"), dataset, name=filename, strict=True)
                    if any(None in row or None in row.values() for row in rows):
                        raise ValueError
                except (OSError, ValueError, csv.Error):
                    fail(f"CSV onleesbaar of ongeldig: {filename}. Controleer de exportkolommen en regels.")
    finally:
        sys.path.remove(str(app))


def private_directory(path):
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.resolve() != path or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        fail(f"Gebruik een eigen, besloten map zonder omleiding: {path}.")


@contextmanager
def lock(path):
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+") as handle:
        try:
            flock(handle, LOCK_EX | LOCK_NB)
        except BlockingIOError:
            fail("Een andere DVK-handeling is bezig. Probeer het zo opnieuw.")
        yield fd


def build(repository, tools, source, output, version, confirm, export_dates=None, *, trial_tree=None):
    if trial_tree is None:
        files = release_files(repository, version)
    else:
        if VERSION or RELEASE or version or not re.fullmatch("[0-9a-f]{40}", trial_tree):
            fail("Ongeldige proefbuild.")
        if git(repository, "cat-file", "-t", trial_tree).strip() != b"tree":
            fail("Verwacht een Git-tree.")
        files = application_files(repository, trial_tree)
    selected = select_sources(source)
    if not confirm(selected):
        return None
    private_directory(output)
    if subprocess.run(["git", "-C", str(output), "rev-parse", "--git-dir"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        fail("Bewaar het distributiepakket buiten iedere Git-checkout.")
    now = datetime.now(timezone.utc)
    stem = f"DVK-macOS-{VERSION or 'A4-proef'}-i{INSTALLER}-{now:%Y%m%d}"
    with lock(output / ".dvk-build.lock"), TemporaryDirectory(prefix=".dvk-build-", dir=output) as temp:
        stage = Path(temp)
        content = stage / "content"
        content.mkdir()
        for name, data in files.items():
            dest = content / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        for name in PACKAGE_FILES:
            origin = (repository / "docs" / "gebruikershandleiding-ledendiensten.md"
                      if name == "Gebruikershandleiding-ledendiensten.md" else tools / name)
            shutil.copyfile(origin, content / name)
            if name == "Start-DVK.command" and VERSION:
                starter = content / name
                starter.write_bytes(starter.read_bytes().replace(b"UNRELEASED", VERSION.encode()))
            if name.endswith(".command"):
                (content / name).chmod(0o700)
        sources = content / "sources"
        sources.mkdir()
        for name in selected:
            path = source / name
            before = path.stat()
            shutil.copyfile(path, sources / name)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
                fail(f"Bronbestand is tijdens het samenstellen gewijzigd: {name}.")
        validate_sources(sources, content / APP)
        manifest = {
            "application_version": VERSION, "release_commit": RELEASE, "installer_version": INSTALLER,
            "assembled_at": now.isoformat(),
            "export_dates": {name: (export_dates or {}).get(name, {"date": None, "origin": "onbekend"})
                             for name in selected if name in (*EXPORTS, HISTORY)},
            "files": {p.relative_to(content).as_posix(): checksum(p)
                      for p in sorted(content.rglob("*")) if p.is_file()},
        }
        if trial_tree:
            manifest.update(trial_only=True, source_tree=trial_tree)
        (content / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        archive = stage / "package.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zipped:
            for path in sorted(content.rglob("*")):
                if path.is_file():
                    zipped.write(path, path.relative_to(content))
        for serial in range(1, 1000):
            output_zip = output / f"{stem}-{serial:03}.zip"
            sidecar = output_zip.with_suffix(".zip.sha256")
            if not os.path.lexists(output_zip) and not os.path.lexists(sidecar):
                break
        else:
            fail("Alle pakketnummers voor vandaag zijn bezet.")
        checksum_file = stage / "checksum"
        checksum_file.write_text(f"{checksum(archive)}  {output_zip.name}\n")
        os.link(archive, output_zip)
        try:
            os.link(checksum_file, sidecar)
        except OSError:
            output_zip.unlink()
            raise
    return output_zip


def read_manifest(path, installer_versions=(INSTALLER,)):
    if not regular(path):
        fail("Manifest ontbreekt of heeft een onverwacht bestandstype.")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if not RELEASE or not VERSION or (manifest["application_version"], manifest["release_commit"]) != (VERSION, RELEASE) or (
            manifest["installer_version"] not in installer_versions
        ):
            fail("Het pakket hoort niet bij deze installatieversie.")
        hashes = manifest["files"]
        if not isinstance(hashes, dict) or not all(isinstance(v, str) and len(v) == 64 for v in hashes.values()):
            fail("Manifest bevat geen bruikbare bestandslijst.")
    except (ValueError, KeyError, TypeError):
        fail("Manifest is onleesbaar of ongeldig.")
    return manifest


def verify_package(package):
    manifest = read_manifest(package / "manifest.json")
    hashes = manifest["files"]
    allowed = {*PACKAGE_FILES, *(f"sources/{name}" for name in (*EXPORTS, *CONFIG, HISTORY))}
    required = {*PACKAGE_FILES, *(f"sources/{name}" for name in (*EXPORTS, *CONFIG)),
                f"{APP}streamlit_app.py", f"{APP}pyproject.toml", f"{APP}dvk/planner_dashboard.css"}
    if not required <= hashes.keys():
        fail("Het pakket mist verplichte bestanden.")
    for name, expected in hashes.items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name:
            fail("Het manifest bevat een ongeldig bestandspad.")
        if name not in allowed and not (name.startswith(APP) and runtime_path(name.removeprefix(APP))):
            fail("Het manifest bevat bestanden buiten de toegestane selectie.")
        path = package / name
        if not regular(path) or path.resolve() != path or checksum(path) != expected:
            fail(f"Bestand ontbreekt of integriteitscontrole mislukt: {name}.")
    actual = {p.relative_to(package).as_posix() for p in package.rglob("*") if not p.is_dir()}
    if actual - hashes.keys() - {"manifest.json", ".DS_Store"}:
        fail("De pakketmap bevat onverwachte bestanden. Pak het originele ZIP-bestand uit in een lege map.")
    return manifest


def platform_check():
    mac = platform.mac_ver()[0]
    arch = platform.machine()
    if sys.platform != "darwin" or not mac or int(mac.split(".")[0]) < 12 or arch not in ARCHITECTURES:
        fail("Gebruik macOS 12 of nieuwer met een native Intel- of Apple Silicon-Python.")
    if sys.version_info[:2] != (3, 13):
        fail("Gebruik Python 3.13 voor macOS. Zie de installatiehandleiding.")
    if arch == "x86_64":
        translated = subprocess.run(["/usr/sbin/sysctl", "-in", "sysctl.proc_translated"],
                                    capture_output=True, text=True)
        if translated.stdout.strip() == "1":
            fail("Gebruik native arm64-Python op Apple Silicon, buiten Rosetta.")
    return arch


def locations(home):
    development = home / "Development"
    data = development / "DVK-Data"
    return development / f"DVK-{VERSION}", development / f"DVK-venv-{VERSION}", data, home / "DVK"


def verify_installed_app(app, manifest):
    hashes = {name.removeprefix("app/"): digest for name, digest in manifest["files"].items()
              if name.startswith(APP)}
    if "code/Prototype/streamlit_app.py" not in hashes:
        fail("De geïnstalleerde code ontbreekt in het manifest.")
    for name, digest in hashes.items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name
                or not runtime_path(name.removeprefix("code/Prototype/"))):
            fail("Het geïnstalleerde manifest bevat een ongeldig codepad.")
        path = app / name
        if not regular(path) or path.resolve() != path or checksum(path) != digest:
            fail(f"De bestaande applicatie wijkt af: {name}. Behoud de map en controleer de installatie.")
    return hashes


def deploy_file(source, destination, executable=False):
    if os.path.lexists(destination):
        return regular(destination) and checksum(destination) == checksum(source)
    with NamedTemporaryFile(dir=destination.parent) as staged:
        with source.open("rb") as file:
            shutil.copyfileobj(file, staged)
        staged.flush()
        os.chmod(staged.name, 0o700 if executable else 0o600)
        os.link(staged.name, destination)
    return True


def progress(log, message):
    print(message, flush=True)
    if log is not None:
        print(message, file=log, flush=True)


def write_state(path, state):
    with NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as staged:
        try:
            json.dump(state, staged)
            staged.flush()
            os.fsync(staged.fileno())
            os.replace(staged.name, path)
        finally:
            Path(staged.name).unlink(missing_ok=True)


def managed_runtime(target, journal, expected):
    marker = target / ".dvk-owner"
    try:
        if (target.is_symlink() or not target.is_dir() or target.resolve() != target
                or target.stat().st_uid != os.getuid() or target.stat().st_mode & 0o077
                or not regular(journal) or not regular(marker)
                or journal.stat().st_uid != os.getuid() or marker.stat().st_uid != os.getuid()):
            return None
        state = json.loads(journal.read_text())
        metadata = target.stat()
        if (state["runtime"] == expected and state["status"] in ("installing", "ready")
                and state["identity"] == [metadata.st_dev, metadata.st_ino]
                and marker.read_text() == state["token"]):
            return state
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def runtime_stage(log, phase, command, lock_fd, env):
    progress(log, f"{phase}…")
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          pass_fds=(lock_fd,), text=True, errors="replace") as process:
        while True:
            try:
                output, _ = process.communicate(timeout=10)
                break
            except subprocess.TimeoutExpired:
                progress(log, f"{phase} · nog bezig…")
            except KeyboardInterrupt:
                if process.poll() is None:
                    process.terminate()
                raise
    if process.returncode:
        # Persist only allowlisted diagnostic categories, never raw subprocess output.
        details = (
            ("hash", "controle van wheel-hash"),
            ("certificate verify", "TLS-certificaatcontrole"),
            ("permission denied", "onvoldoende bestandsrechten"),
            ("no space left", "onvoldoende opslagruimte"),
            ("no matching distribution", "geen passende wheel beschikbaar"),
            ("timed out", "netwerktime-out"),
            ("temporary failure", "tijdelijke verbindingsfout"),
            ("connection", "verbindingsfout"),
            ("version mismatch", "pakket ontbreekt of versie wijkt af"),
            ("has requirement", "afhankelijkheden komen niet overeen"),
            ("modulenotfounderror", "module ontbreekt"),
            ("importerror", "module of native library kon niet worden geladen"),
            ("dyld", "native library kon niet worden geladen"),
        )
        lowered = output.lower()
        reason = next((description for pattern, description in details if pattern in lowered),
                      "proces beëindigd door een signaal" if process.returncode < 0 else "subproces mislukt")
        progress(log, f"{phase} mislukt · {reason} · exitstatus {process.returncode}.")
        fail(f"{phase} mislukt ({reason}). Raadpleeg het installatielogboek en start opnieuw na controle.")
    progress(log, f"{phase} voltooid.")


def verify_runtime(python, requirement, lock_fd, env, log):
    pins = dict(re.findall(r"^([a-zA-Z0-9_-]+)==([^ \n]+) --hash=sha256:[a-f0-9]{64}$",
                           requirement.read_text(), re.MULTILINE))
    if len(pins) != 35:
        fail("Het runtime-lockbestand moet 35 vastgelegde pakketten bevatten.")
    check = """import importlib.metadata as md, json, sys
for name, expected in json.loads(sys.argv[1]).items():
    try:
        installed = md.version(name)
    except md.PackageNotFoundError:
        installed = None
    if installed != expected:
        sys.exit("version mismatch")
"""
    runtime_stage(log, "Pakketversies controleren", [*python, "-c", check, json.dumps(pins)], lock_fd, env)
    runtime_stage(log, "Afhankelijkheden controleren", [*python, "-m", "pip", "--isolated", "check"], lock_fd, env)
    for module in ("streamlit", "numpy", "pandas", "pyarrow", "PIL.Image", "greenlet", "playwright.sync_api"):
        runtime_stage(log, f"Import {module} controleren",
                      [*python, "-c", f"import {module}"], lock_fd, env)


def install_runtime(target, requirement, arch, journal, lock_fd, log, *, require_ready=False):
    expected = {"architecture": arch, "python": "3.13", "lock_sha256": checksum(requirement),
                "path": str(target), "installer": RUNTIME_JOURNAL_VERSION}
    if target.parent.resolve() != target.parent or target.parent.stat().st_uid != os.getuid():
        fail("De ontwikkelmap moet lokaal zijn en van dit gebruikersaccount zijn.")
    env = {name: os.environ[name] for name in ("HOME", "TMPDIR", "LANG") if name in os.environ}
    env.update(PATH="/usr/bin:/bin", PIP_CONFIG_FILE=os.devnull)
    python = [str(target / "bin/python"), "-I", "-B"]
    progress(log, "Python-omgeving controleren…")
    if os.path.lexists(target):
        state = managed_runtime(target, journal, expected)
        if state is None:
            fail("Bestaande Python-omgeving wijkt af. De map is behouden. Vraag de beheerder om hulp.")
        if state["status"] == "ready":
            progress(log, "Bestaande DVK-runtime gevonden.")
            verify_runtime(python, requirement, lock_fd, env, log)
            return
        if require_ready:
            fail("De bestaande installer-2-runtime is onvoltooid. Rond die installatie eerst af.")
        progress(log, "Eigen onvoltooide DVK-runtime gevonden. Veilig opnieuw opbouwen…")
        # Rename before cleanup so an interruption leaves the final path free.
        with TemporaryDirectory(prefix=".dvk-recovery-", dir=target.parent) as recovery:
            target.rename(Path(recovery) / "runtime")
    if require_ready:
        fail("De bestaande installer-2-runtime ontbreekt. Rond die installatie eerst af.")
    with TemporaryDirectory(prefix=".dvk-runtime-", dir=target.parent) as workspace:
        staged = Path(workspace) / "runtime"
        staged.mkdir(mode=0o700)
        token = uuid.uuid4().hex
        (staged / ".dvk-owner").write_text(token)
        metadata = staged.stat()
        state = {"runtime": expected, "identity": [metadata.st_dev, metadata.st_ino],
                 "token": token, "status": "installing"}
        write_state(journal, state)
        staged.rename(target)
    runtime_stage(log, "Python-omgeving aanmaken",
                  [sys.executable, "-I", "-B", "-m", "venv", "--without-pip", str(target)], lock_fd, env)
    runtime_stage(log, "Pip voorbereiden", [*python, "-m", "ensurepip"], lock_fd, env)
    pip = [*python, "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-input"]
    options = ["--only-binary=:all:", "--require-hashes", "-r", str(requirement)]
    with TemporaryDirectory(prefix=".dvk-wheels-", dir=target.parent) as wheels:
        runtime_stage(log, "Runtime-afhankelijkheden downloaden",
                      [*pip, "download", "--index-url", "https://pypi.org/simple/",
                       "--dest", wheels, *options], lock_fd, env)
        runtime_stage(log, "Runtime-afhankelijkheden installeren",
                      [*pip, "install", "--no-index", "--find-links", wheels, *options], lock_fd, env)
    verify_runtime(python, requirement, lock_fd, env, log)
    state["status"] = "ready"
    write_state(journal, state)
    progress(log, "Python-runtime gecontroleerd en gereed.")


def destination_for_settings(home, default):
    settings = home / ".config/dvk/settings.json"
    if not os.path.lexists(settings):
        return default
    try:
        configured = Path(json.loads(settings.read_text())["sportlink_export_directory"])
        if configured.is_absolute() and configured.resolve() == default:
            return default
    except (OSError, ValueError, TypeError, KeyError):
        pass
    fail("Een bestaande DVK-exportmap is onleesbaar of wijkt af. Controleer Databronnen; de instelling is behouden.")


def matches_hash(path, digest):
    return digest is not None and regular(path) and checksum(path) == digest


def launcher_hashes(manifest):
    return {name: manifest["files"].get(name) for name in INSTALLER_2_LAUNCHERS}


def app_hashes(manifest):
    return {name: digest for name, digest in manifest["files"].items() if name.startswith(APP)}


def verify_launcher_receipt(receipt, installed, expected_launchers):
    if app_hashes(receipt) != app_hashes(installed) or launcher_hashes(receipt) != expected_launchers:
        fail("Het overgangsmanifest wijkt af. De bestaande installatie is behouden.")


def verify_upgrade(launcher, installed, incoming):
    current = {name: incoming["files"][name] for name in INSTALLER_2_LAUNCHERS}
    if launcher_hashes(installed) != INSTALLER_2_LAUNCHERS or any(
        installed["files"].get(f"runtime-{arch}.txt") != incoming["files"][f"runtime-{arch}.txt"]
        for arch in ARCHITECTURES
    ):
        fail("Het bestaande installer-2-manifest wijkt af. De installatie is behouden.")
    if not matches_hash(launcher / "Start-DVK.command", current["Start-DVK.command"]):
        fail("De bestaande Start-DVK.command ontbreekt of wijkt af. De installatie is behouden.")
    helper = launcher / "dvk_distribution.py"
    previous = matches_hash(helper, INSTALLER_2_LAUNCHERS[helper.name])
    if not previous and not matches_hash(helper, current[helper.name]):
        fail("De bestaande dvk_distribution.py ontbreekt of wijkt af. De installatie is behouden.")
    receipt_path = launcher / UPGRADE_MANIFEST
    has_receipt = os.path.lexists(receipt_path)
    if has_receipt:
        verify_launcher_receipt(read_manifest(receipt_path), installed, current)
    elif not previous:
        fail("Het overgangsmanifest ontbreekt. De installatie is behouden.")
    return previous, has_receipt


def replace_launcher(package, launcher, entry, has_receipt, log):
    with lock(launcher / ".start.lock"):
        legacy_command = ["-m", "streamlit", "run", str(entry), "--server.address", "127.0.0.1",
                          "--server.port", str(PORT), "--server.headless", "true",
                          "--browser.gatherUsageStats", "false"]
        if listener_matches(server_pid(launcher / ".dvk-server.json"), legacy_command, PORT):
            fail("Stop DVK in het oorspronkelijke startvenster en start de installer opnieuw.")
        progress(log, "Bekende installer-2-launcher vervangen. Applicatie en lokale gegevens blijven behouden.")
        # Publish the receipt first. The old launcher ignores it and remains usable
        # until the single atomic replacement switches the installation to installer 3.
        if not has_receipt and not deploy_file(package / "manifest.json", launcher / UPGRADE_MANIFEST):
            fail("Er bestaat al een afwijkend overgangsmanifest. De installatie is behouden.")
        with NamedTemporaryFile(dir=launcher, delete=False) as staged:
            try:
                source = package / "dvk_distribution.py"
                staged.write(source.read_bytes())
                staged.flush()
                os.fsync(staged.fileno())
                os.replace(staged.name, launcher / source.name)
            finally:
                Path(staged.name).unlink(missing_ok=True)


def install(package, home, arch, log=None):
    progress(log, "Distributiepakket verifiëren…")
    manifest = verify_package(package)
    progress(log, "Distributiepakket geverifieerd.")
    app, runtime, data, launcher = locations(home)
    source_folder = destination_for_settings(home, data / "Sportlink-Exports")
    private_directory(launcher)
    with lock(launcher / ".install.lock") as lock_fd:
        installed = None
        if os.path.lexists(app):
            installed = read_manifest(app / "manifest.json", (2, INSTALLER))
            verify_installed_app(app, installed)
            if app_hashes(installed) != app_hashes(manifest):
                fail("De bestaande installatie wijkt af. De app en database zijn behouden.")
        if installed and installed["installer_version"] == 2:
            previous, has_receipt = verify_upgrade(launcher, installed, manifest)
            install_runtime(runtime, package / f"runtime-{arch}.txt", arch,
                            launcher / ".install-runtime.json", lock_fd, log, require_ready=True)
            if previous:
                replace_launcher(package, launcher, app / "code/Prototype/streamlit_app.py", has_receipt, log)
            progress(log, "Installer 3 is actief. De bestaande applicatie en lokale gegevens zijn behouden.")
            return
        if os.path.lexists(launcher / UPGRADE_MANIFEST):
            fail("Onverwacht overgangsmanifest. De installatie is behouden.")
        for name in INSTALLER_2_LAUNCHERS:
            destination = launcher / name
            if os.path.lexists(destination) and not matches_hash(destination, manifest["files"][name]):
                fail(f"Er bestaat al een afwijkende startvoorziening: {name}. Deze is behouden.")
        if data.resolve() != data or source_folder.resolve() != source_folder:
            fail("De voorgestelde DVK-datamap verwijst naar een andere locatie. Er is niets overschreven.")
        app.parent.mkdir(parents=True, exist_ok=True)
        install_runtime(runtime, package / f"runtime-{arch}.txt", arch,
                        launcher / ".install-runtime.json", lock_fd, log)
        progress(log, "Applicatie en bronbestanden plaatsen…")
        if not os.path.lexists(app):
            with TemporaryDirectory(prefix=".dvk-install-", dir=app.parent) as temp:
                staged = Path(temp) / "app"
                shutil.copytree(package / "app", staged)
                shutil.copyfile(package / "manifest.json", staged / "manifest.json")
                staged.chmod(0o700)
                staged.rename(app)
        source_folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        (data / "Config").mkdir(mode=0o700, exist_ok=True)
        for filename in select_sources(package / "sources"):
            if not deploy_file(package / "sources" / filename, source_folder / filename):
                print(f"Bestaand afwijkend bestand behouden: {filename}.")
        progress(log, "Applicatie en bronbestanden verwerkt. Startvoorziening plaatsen…")
        for name in ("dvk_distribution.py", "Start-DVK.command"):
            if not deploy_file(package / name, launcher / name, executable=name.endswith(".command")):
                fail(f"Afwijkend lokaal bestand behouden: {name}.")
        progress(log, "Startvoorziening gereed. Installatie succesvol afgerond.")
        print(f"DVK geïnstalleerd. Open {launcher / 'Start-DVK.command'} vanuit Finder.")
        print("Stel eventuele Sportlink-toegang afzonderlijk in via de installatiehandleiding.")


def port_busy(port):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return True
    return False


def server_arguments(helper, entry, port):
    return [str(helper), "serve", str(entry), str(port)]


def suppress_checkout_probe(entry):
    checkout_probe = ["git", "-C", str(entry.parent), "rev-parse", "--show-toplevel"]

    def audit(event, arguments):
        if event == "subprocess.Popen" and arguments[0] == "git" and arguments[1] == checkout_probe:
            raise FileNotFoundError("Git-versiedetectie is niet van toepassing op een distributie-installatie.")

    sys.addaudithook(audit)


def serve(home, entry, port):
    app, _, _, _ = locations(home)
    if entry != app / "code/Prototype/streamlit_app.py" or not 1 <= port <= 65535:
        fail("Ongeldige DVK-startopdracht.")
    suppress_checkout_probe(entry)
    from streamlit.web.cli import main as streamlit_main

    sys.argv = ["streamlit", "run", str(entry), "--server.address", "127.0.0.1",
                "--server.port", str(port), "--server.headless", "true", "--browser.gatherUsageStats", "false"]
    streamlit_main()


def server_pid(state):
    try:
        return json.loads(state.read_text()) if regular(state) else None
    except (OSError, ValueError):
        return None


def own_listener(pid, helper, entry, port):
    return listener_matches(pid, server_arguments(helper, entry, port), port)


def listener_matches(pid, expected_command, port):
    if type(pid) is not int or pid <= 0:
        return False
    command = subprocess.run(["/bin/ps", "-ww", "-p", str(pid), "-o", "command="],
                             capture_output=True, text=True)
    if command.returncode or not command.stdout.rstrip().endswith(" " + " ".join(expected_command)):
        return False
    listener = subprocess.run(
        ["/usr/sbin/lsof", "-nP", "-a", "-p", str(pid), f"-iTCP:{port}", "-sTCP:LISTEN", "-Fn"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return f"n127.0.0.1:{port}" in listener.stdout.splitlines()


def is_healthy(url):
    try:
        with build_opener(ProxyHandler({})).open(url + "/_stcore/health", timeout=1) as response:
            return response.status == 200 and response.read(8) == b"ok"
    except OSError:
        return False


def start(home, port=PORT):
    app, runtime, _, launcher = locations(home)
    installed = read_manifest(app / "manifest.json", (2, INSTALLER))
    verify_installed_app(app, installed)
    helper = launcher / "dvk_distribution.py"
    manifest = installed
    if installed["installer_version"] == 2:
        manifest = read_manifest(launcher / UPGRADE_MANIFEST)
        verify_launcher_receipt(manifest, installed, {
            name: checksum(launcher / name) if regular(launcher / name) else None
            for name in INSTALLER_2_LAUNCHERS
        })
    for name, digest in launcher_hashes(manifest).items():
        if not matches_hash(launcher / name, digest):
            fail("De bestaande startvoorziening wijkt af. Controleer de installatie.")
    entry = app / "code/Prototype/streamlit_app.py"
    print(f"DVK {manifest['application_version']} · installer {manifest['installer_version']}\n"
          f"Releasecommit: {manifest['release_commit']}", flush=True)
    url = f"http://127.0.0.1:{port}"
    state = launcher / ".dvk-server.json"
    process = None
    try:
        with lock(launcher / ".start.lock"):
            if port_busy(port):
                if not own_listener(server_pid(state), helper, entry, port) or not is_healthy(url):
                    fail(f"Poort {port} is bezet door een andere of niet-herkende toepassing.")
                subprocess.run(["/usr/bin/open", url], check=True)
                print("DVK draait al. Stop via Ctrl+C in het oorspronkelijke startvenster.")
                return
            # Keep the distribution independent of inherited Python, pip and Sportlink variables.
            env = {name: value for name, value in os.environ.items()
                   if not name.startswith(("PYTHON", "STREAMLIT_")) and name != "SPORTLINK_CLIENT_ID"}
            process = subprocess.Popen(
                [str(runtime / "bin/python"), "-I", "-B", *server_arguments(helper, entry, port)],
                cwd=entry.parent, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            for _ in range(120):
                if process.poll() is not None:
                    fail("DVK kon niet starten. Controleer de installatie en of de poort vrij is.")
                if is_healthy(url) and own_listener(process.pid, helper, entry, port):
                    break
                time.sleep(0.25)
            else:
                fail("DVK werd niet op tijd bereikbaar. Controleer de Python-installatie.")
            state.write_text(json.dumps(process.pid))
        subprocess.run(["/usr/bin/open", url], check=True)
        print(f"DVK is geopend op {url}. Stop met Ctrl+C in dit venster.", flush=True)
        if process.wait():
            fail("DVK is onverwacht gestopt. Start opnieuw of controleer de installatie.")
    except KeyboardInterrupt:
        print("\nDVK wordt gestopt.")
    finally:
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if regular(state) and state.read_text() == json.dumps(process.pid):
                state.unlink()


def build_interactive(home, tools):
    repository = tools.parents[1]
    version = input(f"Vrijgegeven applicatieversie [{VERSION}]: ").strip() or VERSION
    source_path = input("Absolute pad naar de geselecteerde CKC-bronmap: ").strip()
    if not source_path:
        fail("Kies expliciet een bronmap.")
    source = Path(source_path).expanduser().resolve(strict=True)
    print(f"{version} · installer {INSTALLER} · releasecommit {RELEASE}\nBronmap: {source}")
    export_dates = {}

    def confirm(names):
        print("\n".join(f"- {name}" for name in names))
        if input("Zijn deze bronnen geschikt voor overdracht aan de bevoegde ontvanger? Typ JA: ").strip().casefold() != "ja":
            print("Samenstelling geannuleerd.")
            return False
        for name in names:
            if name in (*EXPORTS, HISTORY):
                raw = input(f"Bewezen exportdatum voor {name} (JJJJ-MM-DD of Enter): ").strip()
                if raw:
                    actual = date.fromisoformat(raw).isoformat()
                    origin = input("Herkomst van deze datum (bijv. Sportlink-exportregistratie): ").strip()
                    if not origin:
                        fail("Geef de herkomst van de exportdatum op, of laat de datum leeg.")
                    export_dates[name] = {"date": actual, "origin": origin}
        return True

    archive = build(repository, tools, source, home / "Development/DVK-Distributie",
                    version, confirm, export_dates)
    if archive:
        print(f"Pakket en aparte SHA-256-checksum gereed: {archive}")
        print("Gebruik uitsluitend de beveiligde CKC-overdracht. Een ZIP beschermt de inhoud niet.")


def install_command(home, tools, log_path):
    with os.fdopen(3, "a", encoding="utf-8") as log:
        try:
            progress(log, "Systeemvereisten en Python controleren…")
            arch = platform_check()
            progress(log, f"Systeem geschikt · macOS {platform.mac_ver()[0]} · {arch} · Python {platform.python_version()}.")
            install(tools, home, arch, log)
            return 0
        except KeyboardInterrupt:
            progress(log, "Installatie onderbroken. Open Install-DVK.command opnieuw voor een veilige controle.")
        except DistributionError as error:
            print(f"DVK: {error}", file=sys.stderr, flush=True)
            print("Installatie gestopt. Zie de laatste fase en eventuele foutdetails hierboven.", file=log, flush=True)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            progress(log, f"Installatie gestopt · {type(error).__name__}. Controleer lokale rechten en vrije opslagruimte.")
        print(f"Installatielogboek: {log_path}", file=sys.stderr)
        return 1


def main():
    if not VERSION or not RELEASE:
        sys.exit("A4 is nog niet vrijgegeven.")
    os.umask(0o077)
    home = Path.home().resolve()
    tools = Path(__file__).resolve().parent
    action = sys.argv[1]
    if action == "install":
        return install_command(home, tools, sys.argv[2])
    try:
        platform_check()
        if action == "build":
            build_interactive(home, tools)
        elif action == "start":
            start(home)
        elif action == "serve":
            serve(home, Path(sys.argv[2]), int(sys.argv[3]))
        else:
            fail("Onbekende DVK-installatiehandeling.")
    except DistributionError as error:
        print(f"DVK: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, subprocess.SubprocessError, EOFError):
        print("DVK: de handeling is afgebroken. Controleer de gekozen map, de tag, rechten en invoer.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
