"""Prepare in memory. Publish the entire planning in one SQLite transaction."""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from uuid import uuid4

from .application_services import collect_bookings, store_bookings
from .candidate_context import CandidateContextApplicationService
from .duty_control_presenter import validate_season
from .local_csv_sources import LocalCsvSourceApplicationService
from .planning_session import PlanningCandidateSources, PlanningSession, PlanningSessionApplicationService
from .security import Authorizer, Identity, Permission
from .sportlink_exports import export_access
from .vrijwilligers_adapter import SportlinkVrijwilligersAdapter
from .vrijwilligers_client import SportlinkVrijwilligersClient
from .volunteer_planning import booking_request


def planner_identity():
    return Identity("demo-planner", "Demo planner", frozenset({
        Permission.VIEW_PLANNING, Permission.DECIDE_PROPOSAL, Permission.MANAGE_NO_SHOWS,
    }))


@dataclass(frozen=True)
class PreparedPlanning:
    session: PlanningSession
    sources: PlanningCandidateSources
    occupancy: tuple
    expected: dict


class NewPlanningApplicationService:
    def __init__(self, database, identity):
        self.database = database
        self.identity = identity

    def snapshot(self, uow, period, expected_session_id):
        Authorizer().require(self.identity, Permission.DECIDE_PROPOSAL)
        Authorizer().require(self.identity, Permission.MANAGE_NO_SHOWS)
        sessions = PlanningSessionApplicationService(uow, self.identity)
        current = sessions.current()
        if (current.session_id if current else None) != expected_session_id:
            raise ValueError("Bevestig vervanging van de actuele planning opnieuw.")
        catalog = sessions.catalog()
        accepted = sessions.configuration("catalog")
        classification = sessions.configuration("classifications")
        if not classification or (accepted and accepted.catalog != catalog):
            raise ValueError("Controleer de planningconfiguratie in Databronnen.")
        booking_request(catalog, period, datetime.now().astimezone())
        return dict(previous=expected_session_id, revision=current.source_revision if current else None,
                    catalog=sha256(repr(catalog).encode()).hexdigest(),
                    accepted=accepted.digest if accepted else None, classification=classification.digest,
                    start=period.start.isoformat(), end=period.end.isoformat())

    def checked(self, uow, period, expected):
        if self.snapshot(uow, period, expected["previous"]) != expected:
            raise ValueError("Planning of configuratie gewijzigd. Start opnieuw.")
        return PlanningSessionApplicationService(uow, self.identity)

    def prepare(self, period, expected, source_period, client_id, progress, attempt_id=None, checkpoint=lambda: None):
        source_period = validate_season(source_period)
        with self.database.unit_of_work() as uow:
            sessions = self.checked(uow, period, expected)
            catalog = sessions.catalog()
            classification = sessions.configuration("classifications")
        local = LocalCsvSourceApplicationService()
        progress("Lokale CSV")
        with export_access(local.directory):
            members = local.read_members()

            def volunteers():
                nonlocal occupancy
                persons = local.volunteer_persons(members_text=members)
                progress("Feitelijke inroosteringen")
                now = datetime.now().astimezone()
                window, bindings, status = booking_request(catalog, period, now)
                result = collect_bookings(
                    SportlinkVrijwilligersClient(SportlinkVrijwilligersAdapter()), client_id,
                    bindings, persons, now, window.days, window.weekoffset, catalog.task_codes,
                    period, True, catalog.definitions, checkpoint)
                if any(signal.severity == "ERROR" for signal in result[1]):
                    raise ValueError("Vrijwilligers kon niet worden verwerkt.")
                occupancy = (*result, status, now, catalog)
                progress("Wedstrijdprogramma")

            occupancy = None
            context = CandidateContextApplicationService(self.identity).load(
                period=period, source_period=source_period, client_id=client_id,
                local_sources=local, members_text=members, classification_csv=classification.classification_csv,
                before_programma=volunteers)
            if context.error or context.program is None or occupancy is None:
                raise ValueError("Programma kon niet worden verwerkt.")
            if attempt_id and (context.metadata_status != "verified" or context.metadata.attempt_id != attempt_id):
                raise ValueError("De gepubliceerde exportset is gewijzigd.")
        session = PlanningSession(attempt_id or uuid4().hex, period, catalog=catalog)
        return PreparedPlanning(session, PlanningCandidateSources(context), occupancy, expected)

    def activate(self, prepared, before_commit=lambda: None):
        session = prepared.session
        with self.database.unit_of_work() as uow:
            uow.begin_planning_write(attempt_id=session.session_id)
            sessions = self.checked(uow, session.period, prepared.expected)
            sessions._clear()
            store_bookings(uow, session, *prepared.occupancy)
            uow.planning_sessions.save_candidate_sources(session.session_id, prepared.sources)
            result = sessions.current()
            before_commit()
            uow.commit()
            return result
