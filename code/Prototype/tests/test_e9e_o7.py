"""Presentation and individual correction of the synthetic review work queue."""
from dvk.planning_workqueue import TemporaryPlanning
from dvk.shift_catalog import load_shift_catalog
from dvk.workstream_model import DutyAssignment
from test_e9e_c1 import WEEK
from test_new_planning_9a2 import open_page, sources
from test_volunteer_planning_integration_v05 import snapshot


def review_entries():
    services = [binding.service for binding in load_shift_catalog().bindings(WEEK)]

    def service(day, hour, name):
        return next(s for s in services if s.starts_at.day == day
                    and s.starts_at.hour == hour and s.service_type == name)

    monday = service(7, 18, "Bar korte inzet")
    chamber = service(12, 7, "Commissiekamer")
    bar_early = service(12, 10, "Bar weekend")
    bar_late = service(12, 12, "Bar weekend")
    return (
        ("chamber", chamber),
        ("bar-late", bar_late),
        ("same-first", bar_early),
        ("monday", monday),
        ("same-second", bar_early),
    )


def test_review_orders_work_queue_and_undoes_only_selected_assignment(sources, tmp_path):
    _, calls = sources
    app, db = open_page(tmp_path)
    app.button(key="nav-planning").click().run()
    app.date_input(key="planning-from").set_value(WEEK.start).run()
    app.button(key="activate-planning").click().run()
    assert not app.exception
    with db.unit_of_work() as uow:
        for index, (assignment_id, service) in enumerate(review_entries()):
            assignment = DutyAssignment(assignment_id, f"proposal-{index}", service.service_id,
                                        f"SYNTH-{index}", "member", 1, "synthetic-planner")
            uow.temporary_planning.add(TemporaryPlanning(assignment, service))
        uow.commit()
    before = snapshot(db)
    calls.clear()

    fresh, _ = open_page(tmp_path)
    fresh.button(key="nav-planning").click().run()
    fresh.button(key="resume-planning").click().run()
    fresh.button(key="planner-review").click().run()
    assert not fresh.exception

    def undo_ids():
        prefix = "planner-undo-review-"
        return [button.key.removeprefix(prefix) for button in fresh.button
                if (button.key or "").startswith(prefix)]

    order = ["monday", "same-first", "same-second", "bar-late", "chamber"]
    assert undo_ids() == order
    labels = [node.value for node in fresh.markdown if " — Persoon onbekend" in node.value]
    assert len(labels) == len(order)
    assert ["18:00" in labels[0], "10:00" in labels[1], "10:00" in labels[2],
            "12:30" in labels[3], "07:30" in labels[4]] == [True] * 5
    initial_free = int(next(m.value for m in fresh.metric if m.label == "Vrije capaciteit"))

    fresh.button(key="planner-undo-review-same-second").click().run()
    assert not fresh.exception
    assert undo_ids() == ["monday", "same-first", "bar-late", "chamber"]
    after = snapshot(db)
    assert after[1] == tuple(entry for entry in before[1] if entry.assignment.assignment_id != "same-second")
    assert after[0] == before[0] and after[2] == before[2]
    assert int(next(m.value for m in fresh.metric if m.label == "Vrije capaciteit")) == initial_free + 1
    assert calls == []
