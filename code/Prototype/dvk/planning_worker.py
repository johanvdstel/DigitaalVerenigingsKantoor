"""One gated source cycle after verified publication. Never replay on recovery."""
from datetime import date
from pathlib import Path
import sys

from . import rpa_state as state
from .new_planning import NewPlanningApplicationService, planner_identity
from .persistence import SQLiteDatabase
from .planning import PlanningPeriod
from .sportlink_config import load_sportlink_client_id
from .sportlink_exports import EXPORT_FILENAMES, default_export_directory, export_access
from .export_set import destination_state


def database():
    return SQLiteDatabase(Path(__file__).resolve().parents[1] / "dvk_v05.sqlite")


def run(folder):
    aid = folder.name
    item = state.active(aid)
    if folder != state.attempt_path(aid) or item["phase"] != "processing" or not item.get("published"):
        raise ValueError
    plan = item["plan"]
    period = PlanningPeriod(date.fromisoformat(plan["start"]), date.fromisoformat(plan["end"]))
    service = NewPlanningApplicationService(database(), planner_identity())

    def checkpoint():
        if (folder / "cancel.request").exists():
            raise InterruptedError

    def progress(step):
        checkpoint()
        state.write(folder / "stage.json", {"stage": step})

    progress("Configuratie")
    target = default_export_directory().resolve(strict=True)
    if str(target) != item["directory"]:
        raise ValueError
    prepared = service.prepare(period, plan, item["season"].replace("/", "-"),
                               load_sportlink_client_id(), progress, aid, checkpoint)
    progress("Opslag")
    with state.control(), export_access(target):
        checkpoint()
        current = state.active(aid)
        files = destination_state(target)
        if current != item or any(files[name] != item["hashes"][key] for key, name in EXPORT_FILENAMES.items()):
            raise ValueError
        with state.lock(state.base() / "cancel.lock"):
            checkpoint()
            state.save(item, "activating")
        service.activate(prepared, checkpoint)


def complete(item, lost, forced):
    aid = item["id"]
    folder = state.attempt_path(aid)
    with database().unit_of_work(migrate_schema=False) as uow:
        session = uow.planning_sessions.get()
    if session and session.session_id == aid:
        item["activated"] = True
        state.finish(item, "gestart")
    elif lost or forced or (folder / "cancel.request").exists():
        state.finish(item, "afgebroken", "OWNER_LOST" if lost else "FORCED" if forced else "CANCELLED")
    else:
        stage = (state.read(folder / "stage.json") or {}).get("stage")
        code = {"Configuratie": "CONFIG", "Lokale CSV": "CSV", "Feitelijke inroosteringen": "VOLUNTEERS",
                "Wedstrijdprogramma": "PROGRAM", "Opslag": "STORAGE"}.get(stage, "PREPARATION")
        state.finish(item, "mislukt", code)


if __name__ == "__main__":
    if sys.stdin.buffer.read(1) != b"G":
        sys.exit(1)
    run(Path(sys.argv[1]))
