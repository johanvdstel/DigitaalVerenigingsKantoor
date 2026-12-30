"""Deterministic AppTest source cycle with the current synthetic HOME exports."""
from dvk.sportlink_config import load_sportlink_client_id
from dvk import rpa_application as app, rpa_state as state
from dvk.new_planning import NewPlanningApplicationService, planner_identity
from dvk.duty_control_presenter import suggested_season
from dvk.vrijwilligers_client import VrijwilligersFetchError

def staged_start(database, period, previous, manual=None):
    service = NewPlanningApplicationService(database, planner_identity())
    with database.unit_of_work() as uow:
        plan = service.snapshot(uow, period, previous)
    if manual:
        data, before, season = manual
        app.publish_export_set(app.default_export_directory(), data, confirmed=True, expected_state=before)
    else:
        season = suggested_season(period.start)
    try:
        prepared = service.prepare(period, plan, season, load_sportlink_client_id(), lambda _: None)
    except VrijwilligersFetchError:
        raise ValueError("Vrijwilligers niet beschikbaar") from None
    session = service.activate(prepared)
    aid = session.session_id

    state.finish(dict(id=aid, started=state.now(), phase="processing", plan=plan,
                      published=True, activated=True), "gestart")
    return aid
