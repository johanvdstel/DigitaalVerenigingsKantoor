"""E9E-O6 regression with synthetic teams, fixture exports and mocked APIs."""
from dataclasses import replace
from datetime import date

import pytest

from dvk.programma_client import ProgrammaFetchResult, SportlinkProgrammaClient
from dvk.shift_catalog import load_shift_catalog
from dvk.sportlink_exports import EXPORT_FILENAMES
from dvk.vrijwilligers_client import SportlinkVrijwilligersClient, VrijwilligersFetchResult
from test_candidate_context_v05 import context, csv_bytes, exports, propose
from test_e9e_c1 import WEEK
from test_e9b_functional import button_with
from test_iteration9_candidates_v05 import assess, slot
from test_new_planning_9a2 import open_page, sources
from test_programma_team_linking_v05 import row as match_row
from test_volunteer_planning_integration_v05 import people, row as booking_row, snapshot


def tuesday_evening():
    service = slot(20)
    return replace(service, starts_at=service.starts_at.replace(day=27),
                   ends_at=service.ends_at.replace(day=27))


@pytest.mark.parametrize("team", ["O21", "O23-1", "MO23", "Senioren"])
@pytest.mark.parametrize("born", [date(2010, 1, 1), date(1990, 1, 1)])
def test_weekday_senior_home_overlap_is_a_veto(team, born):
    service = tuesday_evening()
    assert service.starts_at.weekday() == 1
    _, _, _, assessment = assess(team, service=service, kickoff=21, born=born)
    assert (assessment.eligible, assessment.preference, assessment.match_relation) == (
        False, "none", "home_match_overlaps_service",
    )


@pytest.mark.parametrize(("team", "born", "side", "kickoff", "eligible", "group"), [
    ("O23-1", 2010, "away", 21, False, "none"),
    ("O23-1", 2010, "home", 17, True, "preferred"),
    ("O20-1", 2010, "home", 21, True, "preferred"),
    ("O20-1", 1990, "home", 21, False, "none"),
    ("O20-1", 2010, "away", 21, False, "none"),
    ("O20-1", 2010, "home", 17, True, "preferred"),
    ("O20-1", 2010, "away", 17, True, "avoid"),
])
def test_weekday_match_groups(team, born, side, kickoff, eligible, group):
    service = tuesday_evening()
    _, _, _, assessment = assess(team, service=service, kickoff=kickoff, side=side,
                                 born=date(born, 1, 1))
    assert (assessment.eligible, assessment.preference) == (eligible, group)


def team_csv(registrations):
    rows = [
        {"Rel. code": person, "Team": team, "Teamsoort": kind, "Teamrol": role,
         "Spelend lid": playing, "Speeldag": "Algemeen/Zaterdag"}
        for person, team, kind, role, playing in registrations
    ]
    return csv_bytes(list(rows[0]), rows)


@pytest.mark.parametrize(("registrations", "eligible", "group", "team"), [
    ([("O23-1", "Bond", "Technische staf", "Nee")], True, "neutral", None),
    ([("O23-1", "Bond", "Trainer", "Ja"), ("O23-1", "Vereniging", "Teamspeler", "Ja"),
      ("O23-1", "Bond", "Teamspeler", "Nee")], True, "neutral", None),
    ([("O23-1", "Bond", "Technische staf", "Nee"), ("O17-1", "Bond", "Teamspeler", "Ja")],
     True, "youth_home", "O17-1"),
    ([("O23-1", "Bond", "Teamspeler", "Ja"), ("O17-1", "Bond", "Teamspeler", "Ja")],
     False, "none", "O23-1"),
])
def test_only_qualifying_registrations_supply_match_context(registrations, eligible, group, team):
    data = exports()
    data["teams"] = team_csv([("M1", *registration) for registration in registrations])
    rows = [match_row(f"CKC {name}", wedstrijdcode=f"SYNTH-{name}",
                      wedstrijddatum="2026-10-24T11:00:00+0200")
            for name in sorted({registration[0] for registration in registrations})]
    ctx = context(data, rows)
    assert len(ctx.program.matches) == len(rows)
    assert len(ctx.source.team_memberships) == len(registrations)
    assessment, = propose(ctx).assessments
    assert (assessment.eligible, assessment.preference, assessment.team_id) == (eligible, group, team)


@pytest.mark.parametrize("hours", [0, 10])
def test_staff_duty_and_existing_mismatch(hours):
    data = exports(functions=[{"Rel. code": "M1", "Functie": "Trainer Senioren"}],
                   hours=[("M1", hours, 0, 0, 0, hours)])
    data["teams"] = team_csv([("M1", "O23-1", "Bond", "Technische staf", "Nee")])
    result = propose(context(data, [match_row("CKC O23-1",
                                             wedstrijddatum="2026-10-24T11:00:00+0200")]))
    control, = result.controls
    assert control.expectation.status == "vrijgesteld"
    assert bool(result.planned) == bool(hours)
    assert control.status == ("afwijking" if hours else "overeenkomst")
    if hours:
        assessment, = result.assessments
        assert assessment.eligible and assessment.preference == "neutral"
        assert control.duty_records[0].registration.required_hours == hours
        assert control.expectation.expected_required_hours == 0


def test_tuesday_761_resume_assign_and_undo_without_source_reads(sources, tmp_path, monkeypatch):
    folder, calls = sources
    members = [dict(pid=pid, born=born, team=team) for pid, born, team in (
        ("M1", "01-01-2010", "O23-1"), ("M2", "01-01-1990", "O23-1"),
        ("M3", "01-01-1990", "O23-1"), ("M4", "01-01-1990", "Senioren"),
    )]
    data = exports(members=members, hours=[
        (pid, hours, 0, 0, 0, hours)
        for pid, hours in (("M1", 10), ("M2", 10), ("M3", 8), ("M4", 9))
    ])
    data["teams"] = team_csv([
        ("M1", "O23-1", "Bond", "Teamspeler", "Ja"),
        ("M2", "O23-1", "Bond", "Teamspeler", "Ja"),
        ("M3", "O23-1", "Bond", "Technische staf", "Nee"),
        ("M4", "Senioren", "Bond", "Teamspeler", "Ja"),
    ])
    for key, contents in data.items():
        (folder / EXPORT_FILENAMES[key]).write_bytes(contents)
    binding = next(b for b in load_shift_catalog().bindings(WEEK)
                   if b.task_code == "761" and b.service.starts_at.day == 8)
    service = binding.service
    assert (service.starts_at.strftime("%H:%M"), service.ends_at.strftime("%H:%M")) == ("20:00", "22:30")

    def program(self, **kwargs):
        calls.append(("program", None))
        return ProgrammaFetchResult((match_row("CKC O23-1", wedstrijddatum="2026-12-08T20:30:00+0100"),))

    def volunteers(self, *, task_code, **kwargs):
        calls.append(("volunteers", task_code))
        booking = dict(booking_row(service, people()[0]), naam="Afgeschermd")
        return VrijwilligersFetchResult(task_code, (booking,) if task_code == "761" else ())

    monkeypatch.setattr(SportlinkProgrammaClient, "fetch_rows", program)
    monkeypatch.setattr(SportlinkVrijwilligersClient, "fetch_rows", volunteers)
    app, db = open_page(tmp_path)
    app.button(key="nav-planning").click().run()
    app.date_input(key="planning-from").set_value(WEEK.start).run()
    app.button(key="activate-planning").click().run()
    assert not app.exception
    original = app.session_state["candidate-context"]
    assert original.program.links[0].method == "unique_name"
    assert len(original.program.team_memberships) == 4
    assert len(snapshot(db)[0]) == 1
    calls.clear()

    fresh, _ = open_page(tmp_path)
    fresh.button(key="nav-planning").click().run()
    fresh.button(key="resume-planning").click().run()
    assert fresh.session_state["candidate-context"] == original
    fresh.button(key=f"planner-duty-{service.service_id}").click().run()
    assert not fresh.exception
    assert any("O23-1" in item.value and "20:30" in item.value for item in fresh.markdown)
    initial_free = int(next(m.value for m in fresh.metric if m.label == "Vrije capaciteit"))

    def candidate_names():
        return [b.label for b in fresh.button if (b.key or "").startswith("candidate-detail-")]

    assert candidate_names() == ["Synthetisch lid M4", "Synthetisch lid M3"]
    fresh.checkbox(key="planner-free-only").check().run()
    button_with(fresh, "candidate-detail-").click().run()
    next(c for c in fresh.checkbox if c.key.startswith("candidate-pick-")).check().run()
    fresh.button(key="planner-assign").click().run()
    assert not fresh.exception and len(snapshot(db)[1]) == 1
    assert int(next(m.value for m in fresh.metric if m.label == "Vrije capaciteit")) == initial_free - 1
    assert next(m.value for m in fresh.metric if m.label == "Ingeroosterd in Sportlink") == "1"
    button_with(fresh, "planner-undo-duty-").click().run()
    assert not fresh.exception and not snapshot(db)[1]
    assert int(next(m.value for m in fresh.metric if m.label == "Vrije capaciteit")) == initial_free
    assert candidate_names() == ["Synthetisch lid M4", "Synthetisch lid M3"]
    assert calls == []
