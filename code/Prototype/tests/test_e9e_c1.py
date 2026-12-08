"""The period-scoped Programma status and the corrected CKC-style week."""
from dataclasses import replace
from datetime import date, time


from dvk.planning import PlanningPeriod, build_planning_overview
from dvk.shift_catalog import ShiftCatalog, ShiftDefinition, StaffingRule, WeeklySlot
from dvk.volunteer_planning import VolunteerPlanningApplicationService
from test_candidate_context_v05 import context, propose
from test_new_planning_9a2 import open_page
from test_programma_team_linking_v05 import row as match
from test_volunteer_planning_integration_v05 import IDENTITY, people, row, seed_work, snapshot, sync


WEEK = PlanningPeriod(date(2026, 12, 7), date(2026, 12, 13))


def test_program_signals_follow_service_period_without_changing_proposals():
    baseline = context()
    dates = ("2026-10-24", "2026-10-30", "2026-10-31", "")
    rows = [match("CKC Onbekend", wedstrijdcode=f"SYNTH-{i}",
                  wedstrijddatum=f"{day}T11:00:00+01:00" if day else "")
            for i, day in enumerate(dates)]
    scoped = context(rows=rows)
    assert scoped.skipped_team_matches == 3
    assert sum(d.description.startswith("Buiten de actuele roosterperiode")
               for d in scoped.diagnostic_details) == 1
    assert propose(scoped).planned == propose(baseline).planned
    error = context(rows=[match(wedstrijdcode="", wedstrijddatum="2026-10-31T11:00:00+01:00")])
    assert error.error is None
    from dvk.candidate_context import PROGRAM_CONTEXT_ERROR
    from dvk.persistence.candidate_sources import decode_sources, encode_sources
    from dvk.planning_session import PlanningCandidateSources
    import json
    payload = json.loads(encode_sources("synthetic", PlanningCandidateSources(error)))
    payload["context"]["error"] = PROGRAM_CONTEXT_ERROR
    assert decode_sources(json.dumps(payload), "synthetic").context.error is None
    assert any("Buiten de actuele roosterperiode" in d.description for d in error.diagnostic_details)


def reference_catalog():
    definitions = (
        ShiftDefinition("741", "Bar weekend", 2.5, 2, 4, (StaffingRule("vrijdag", 1, 2),)),
        ShiftDefinition("761", "Bar Zo-Do", 2.5, 1, 2),
        ShiftDefinition("701", "Bar korte inzet", 1, 1, 2),
        ShiftDefinition("442", "Commissiekamer", 2.5, 1, 2),
    )
    slots = [
        WeeklySlot(0, time(18), time(19), "701"), WeeklySlot(0, time(19), time(20), "701"),
        WeeklySlot(0, time(20), time(22, 30), "761"),
        WeeklySlot(1, time(18), time(22, 30), "761"),
        WeeklySlot(2, time(17), time(18), "701"), WeeklySlot(2, time(18), time(19), "701"),
        WeeklySlot(2, time(19), time(22, 30), "761"),
        WeeklySlot(3, time(18), time(22, 30), "761"),
        WeeklySlot(4, time(20, 30), time(23), "741"),
        WeeklySlot(6, time(10), time(12, 30), "761"), WeeklySlot(6, time(12, 30), time(15), "761"),
    ]
    edges = [time(7, 30), time(10), time(12, 30), time(15), time(17, 30), time(20), time(22, 30)]
    slots.extend(WeeklySlot(5, start, end, code) for start, end in zip(edges, edges[1:])
                 for code in ("741", "442"))
    return ShiftCatalog(definitions, tuple(slots))


def test_reference_roster_resume_review_and_recovery(tmp_path):
    app, db = open_page(tmp_path)
    catalog = reference_catalog()
    bindings = catalog.bindings(WEEK)
    ps = people(4)
    payloads = {code: [] for code in catalog.task_codes}
    counts = iter([2, 0, 0, 0, 1, 2, 1, 3, 0, 3, 1, 3, 2, 1, 2, 4, 0, 0, 0, 0, 0, 0, 0])
    for binding in bindings:
        payloads[binding.task_code].extend(row(binding.service, person) for person in ps[:next(counts)])
    tuesday = next(b.service for b in bindings if b.service.starts_at.day == 8)
    friday = next(b.service for b in bindings if b.service.starts_at.day == 11)
    for code, start, end, selected in (
        ("701", 18, time(19), ps[:2]), ("701", 19, time(20), ps[1:3]),
        ("761", 20, time(22, 30), ps[:1]),
    ):
        short = replace(tuesday, starts_at=tuesday.starts_at.replace(hour=start),
                        ends_at=tuesday.ends_at.replace(hour=end.hour, minute=end.minute))
        payloads[code].extend(row(short, person) for person in selected)
    payloads["761"].extend(row(friday, person) for person in ps[:2])
    error, requests = sync(db, catalog, payloads, persons=ps, period=WEEK)
    assert error is None and len(requests) == 4
    with db.unit_of_work() as uow:
        service = VolunteerPlanningApplicationService(uow, IDENTITY, catalog)
        roster = service.roster(WEEK)
        services, needs, _, _ = service.planning_data(WEEK)
        overview = build_planning_overview(period=WEEK, services=services, staffing_needs=needs)
        assert roster.exact_count == 25 and roster.discrepancy_count == 7
        assert roster.affected_ids == {tuesday.service_id, friday.service_id}
        assert len(uow.sportlink_bookings.all()) == 32
        assert (len(services), sum(n.maximum_staff for n in needs)) == (23, 58)
        thursday = next(r for r in overview.services if r.starts_at.day == 10)
        assert thursday.source_known and (thursday.confirmed_occupancy, thursday.maximum_staff) == (3, 2)
        former_extra = roster.discrepancies[0].bookings[0].service
    seed_work(db, former_extra)
    before = snapshot(db)
    app.button(key="nav-planning").click().run()
    app.button(key="resume-planning").click().run()
    app.checkbox(key="planner-free-only").check().run()
    app.button(key=f"planner-duty-{tuesday.service_id}").click().run()
    assert not app.exception and app.button(key="planner-assign").disabled
    metrics = {m.label: m.value for m in app.metric}
    assert [metrics[k] for k in ("Diensten", "Totale capaciteit", "Ingeroosterd in Sportlink",
                                 "Tijdelijk ingedeeld in DVK", "Vrije capaciteit")] == [
        "23", "58", "Onvolledig", "1", "Onbekend"]
    assert any("25 boekingen exact gekoppeld, 7 afwijkend" in c.value for c in app.caption)
    assert not any('<div class="planner-occupancy-bar"' in node.proto.body for node in app.get("html"))
    app.button(key="planner-review").click().run()
    assert any("buiten de catalogus" in w.value for w in app.warning)
    assert snapshot(db) == before
    next(b for b in app.button if (b.key or "").startswith("planner-undo-review-")).click().run()
    assert not snapshot(db)[1]
    assert sync(db, catalog, {}, persons=ps, period=WEEK)[0] is None
    app.button(key="close-planning-review").click().run()
    assert not app.exception
    assert any('<div class="planner-occupancy-bar"' in node.proto.body for node in app.get("html"))
