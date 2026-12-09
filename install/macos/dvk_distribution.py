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
import venv
import zipfile

VERSION = "v0.5.0"
RELEASE = "e0b46f3ad4811219a993fc7b43ccd9c4cb7bff3f"
INSTALLER = 1
ARCHITECTURES = ("arm64", "x86_64")
APP = "app/code/Prototype/"
EXPORTS = ("Leden.csv", "Functies.csv", "Commissies.csv", "Teams.csv", "Overzicht per periode.csv")
CONFIG = ("shift_definitions.csv", "shift_week_pattern.csv", "function_classification.csv")
HISTORY = "Overzicht per periode vorig seizoen.csv"
WRAPPERS = ("Install-DVK.command", "Start-DVK.command", "dvk_distribution.py")
DOCS = ("Installatiehandleiding.md", "Distributiehandleiding.md", "I3-acceptatie.md")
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
    if version != VERSION or git(repository, "rev-parse", f"refs/tags/{version}^{{commit}}").decode().strip() != RELEASE:
        fail("Kies de gecontroleerde tag v0.5.0 met de vastgelegde releasecommit.")
    directory = "code/Prototype/"
    paths = git(repository, "ls-tree", "-r", "-z", RELEASE, "--", directory).decode().split("\0")
    selected = {}
    for entry in filter(None, paths):
        metadata, name = entry.split("\t", 1)
        if runtime_path(name.removeprefix(directory)):
            if not metadata.startswith(("100644 blob ", "100755 blob ")):
                fail("De release bevat een onverwacht bestandstype.")
            selected[f"app/{name}"] = git(repository, "show", f"{RELEASE}:{name}")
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
        yield


def build(repository, tools, source, output, version, confirm, export_dates=None):
    files = release_files(repository, version)
    selected = select_sources(source)
    if not confirm(selected):
        return None
    private_directory(output)
    if subprocess.run(["git", "-C", str(output), "rev-parse", "--git-dir"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        fail("Bewaar het distributiepakket buiten iedere Git-checkout.")
    now = datetime.now(timezone.utc)
    stem = f"DVK-macOS-{VERSION}-i{INSTALLER}-{now:%Y%m%d}"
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


def read_manifest(path):
    if not regular(path):
        fail("Manifest ontbreekt of heeft een onverwacht bestandstype.")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if (manifest["application_version"], manifest["release_commit"], manifest["installer_version"]) != (VERSION, RELEASE, INSTALLER):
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


def install_runtime(target, requirement, arch):
    marker = target / ".dvk-runtime.json"
    expected = {"architecture": arch, "python": "3.13", "lock_sha256": checksum(requirement)}
    if os.path.lexists(target):
        try:
            if regular(marker) and json.loads(marker.read_text()) == expected and (target / "bin/python").is_file():
                return
        except (OSError, ValueError):
            pass
        fail(f"Bestaande Python-omgeving wijkt af: {target}. De map is behouden.")
    target.mkdir(mode=0o700)
    try:
        venv.EnvBuilder(with_pip=True).create(target)
        command = [str(target / "bin/python"), "-I", "-B", "-m", "pip", "--isolated",
                   "--disable-pip-version-check", "install", "--index-url", "https://pypi.org/simple/",
                   "--only-binary=:all:", "--require-hashes", "-r", str(requirement)]
        result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if result.returncode:
            fail("Runtime-installatie mislukt. Controleer internettoegang tot PyPI en de Python-versie.")
        marker.write_text(json.dumps(expected) + "\n")
    except BaseException:
        # This directory was created here and was never published as installed.
        shutil.rmtree(target)
        raise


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


def install(package, home, arch):
    manifest = verify_package(package)
    app, runtime, data, launcher = locations(home)
    source_folder = destination_for_settings(home, data / "Sportlink-Exports")
    private_directory(launcher)
    with lock(launcher / ".install.lock"):
        if os.path.lexists(app):
            installed = read_manifest(app / "manifest.json")
            existing = verify_installed_app(app, installed)
            expected = {p.removeprefix("app/"): h for p, h in manifest["files"].items() if p.startswith(APP)}
            if existing != expected:
                fail("De bestaande installatie wijkt af. De app en database zijn behouden.")
        for name in ("Start-DVK.command", "dvk_distribution.py"):
            destination = launcher / name
            if os.path.lexists(destination) and (
                not regular(destination) or checksum(destination) != checksum(package / name)
            ):
                fail(f"Er bestaat al een afwijkende startvoorziening: {name}. Deze is behouden.")
        if data.resolve() != data or source_folder.resolve() != source_folder:
            fail("De voorgestelde DVK-datamap verwijst naar een andere locatie. Er is niets overschreven.")
        app.parent.mkdir(parents=True, exist_ok=True)
        install_runtime(runtime, package / f"runtime-{arch}.txt", arch)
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
        for name in ("dvk_distribution.py", "Start-DVK.command"):
            if not deploy_file(package / name, launcher / name, executable=name.endswith(".command")):
                fail(f"Afwijkend lokaal bestand behouden: {name}.")
        print(f"DVK geïnstalleerd. Open {launcher / 'Start-DVK.command'} vanuit Finder.")
        print("Stel eventuele Sportlink-toegang afzonderlijk in via de installatiehandleiding.")


def port_busy(port):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return True
    return False


def own_listener(pid, app, port):
    if type(pid) is not int or pid <= 0:
        return False
    command = subprocess.run(["/bin/ps", "-ww", "-p", str(pid), "-o", "command="],
                             capture_output=True, text=True)
    if command.returncode or f"-m streamlit run {app}" not in command.stdout:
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
    manifest = read_manifest(app / "manifest.json")
    verify_installed_app(app, manifest)
    entry = app / "code/Prototype/streamlit_app.py"
    print(f"DVK {VERSION} · installer {INSTALLER}\nReleasecommit: {RELEASE}", flush=True)
    url = f"http://127.0.0.1:{port}"
    state = launcher / ".dvk-server.json"
    process = None
    try:
        with lock(launcher / ".start.lock"):
            try:
                previous = json.loads(state.read_text()) if regular(state) else None
            except (OSError, ValueError):
                previous = None
            if port_busy(port):
                if not own_listener(previous, entry, port) or not is_healthy(url):
                    fail(f"Poort {port} is bezet door een andere of niet-herkende toepassing.")
                subprocess.run(["/usr/bin/open", url], check=True)
                print("DVK draait al. Stop via Ctrl+C in het oorspronkelijke startvenster.")
                return
            # Keep the distribution independent of inherited Python, pip and Sportlink variables.
            env = {name: value for name, value in os.environ.items()
                   if not name.startswith(("PYTHON", "STREAMLIT_")) and name != "SPORTLINK_CLIENT_ID"}
            process = subprocess.Popen(
                [str(runtime / "bin/python"), "-I", "-B", "-m", "streamlit", "run", str(entry),
                 "--server.address", "127.0.0.1", "--server.port", str(port),
                 "--server.headless", "true", "--browser.gatherUsageStats", "false"],
                cwd=entry.parent, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            for _ in range(120):
                if process.poll() is not None:
                    fail("DVK kon niet starten. Controleer de installatie en of de poort vrij is.")
                if is_healthy(url) and own_listener(process.pid, entry, port):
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
        if input("Zijn deze bronnen geschikt voor overdracht aan de bevoegde ontvanger? Typ JA: ").strip() != "JA":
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


def main():
    os.umask(0o077)
    home = Path.home().resolve()
    tools = Path(__file__).resolve().parent
    try:
        arch = platform_check()
        action = sys.argv[1]
        if action == "build":
            build_interactive(home, tools)
        elif action == "install":
            install(tools, home, arch)
        elif action == "start":
            start(home)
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
