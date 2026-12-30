"""One planner, one active period; catalog supply and Sportlink facts stay separate."""
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .application_services import NoShowApplicationService
from .planning import PlanningSourceStatus
from .planning_session import active_source
from .security import Authorizer, Permission
from .staffing import calculate_staffing_need
from .vrijwilligers_client import VrijwilligersFetchError
from .vrijwilligers_adapter import same_task_group, overlaps_service_date
from .shift_catalog import service_key

TZ = ZoneInfo("Europe/Amsterdam")


@dataclass(frozen=True)
class VolunteerWindow:
    days: int
    weekoffset: int


def request_window(period, today: date) -> VolunteerWindow:
    """Keep the accepted -1/60 window unless a wider window is necessary.

    Sportlink documents weekoffset as weeks relative to the current week/day.
    Start at least a full week before the selected date. Count days through the
    end from that Monday, which also covers a day-relative server anchor.
    No form input can narrow this application-owned request.
    """
    monday = today - timedelta(days=today.weekday())
    offset = min(-1, (period.start - monday).days // 7 - 1)
    earliest = monday + timedelta(weeks=offset)
    return VolunteerWindow(max(60, (period.end - earliest).days + 1), offset)


@dataclass(frozen=True)
class RosterDiscrepancy:
    reason: str
    bookings: tuple
    affected: tuple


@dataclass(frozen=True)
class ReconciledRoster:
    bookings_by_service: dict
    discrepancies: tuple[RosterDiscrepancy, ...]
    affected_ids: frozenset[str]

    @property
    def exact_count(self):
        return sum(map(len, self.bookings_by_service.values()))

    @property
    def discrepancy_count(self):
        return sum(len(issue.bookings) for issue in self.discrepancies)


def reconcile_roster(bindings, bookings):
    by_key = {service_key(b.task_code, b.service.starts_at, b.service.ends_at): b for b in bindings}
    exact = defaultdict(list)
    unmatched = defaultdict(list)
    for booking in bookings:
        key = service_key(booking.task_code, booking.starts_at, booking.ends_at)
        if binding := by_key.get(key):
            exact[binding.service.service_id].append(booking)
        else:
            unmatched[key].append(booking)
    discrepancies = []
    affected_ids = set()
    for key, group in unmatched.items():
        code, start, end = key
        same_interval = tuple(b for k, b in by_key.items() if k[1:] == (start, end))
        related = tuple(b for b in bindings if same_task_group(code, b.task_code)
                        and overlaps_service_date(group[0].starts_at, group[0].ends_at, b.service))
        affected = related or same_interval
        if not affected:
            reason = "Geen overeenkomstige catalogusdienst"
        elif len(affected) > 1:
            reason = "Meerdere mogelijk getroffen catalogusdiensten"
        elif affected[0] in same_interval:
            reason = "Afwijkende Sportlink-taakcode"
        else:
            reason = "Afwijkend diensttijdvak"
        affected_ids.update(b.service.service_id for b in affected)
        discrepancies.append(RosterDiscrepancy(reason, tuple(group), affected))
    return ReconciledRoster({key: tuple(value) for key, value in exact.items()},
                            tuple(discrepancies), frozenset(affected_ids))


class VolunteerPlanningApplicationService:
    def __init__(self, uow, identity, catalog):
        session = uow.planning_sessions.get()
        self.uow, self.identity = uow, identity
        self.session_id = session.session_id if session else None
        self.catalog = session.catalog if session and session.catalog is not None else catalog

    def source(self, period):
        Authorizer().require(self.identity, Permission.VIEW_PLANNING)
        success = self.uow.sportlink_bookings.refresh_state()
        failure = self.uow.sportlink_bookings.refresh_state("attempt")
        matching = (current := active_source(self.uow, period)) is not None and current.catalog is not None and current.session_id == self.session_id and success is not None and (success["start"], success["end"], tuple(success["codes"])) == (
            period.start.isoformat(), period.end.isoformat(), self.catalog.task_codes)
        return success, failure, matching

    def service_bindings(self, period):
        return self.catalog.bindings(period)

    def roster(self, period):
        return reconcile_roster(self.service_bindings(period), self.bookings(period))

    def service_names(self, period):
        roster = self.roster(period)
        return {b.service.service_id: ", ".join(x.volunteer_name for x in
                roster.bookings_by_service.get(b.service.service_id, ())) or "geen namen"
                for b in self.service_bindings(period)}

    def planning_data(self, period, *, roster=None):
        success, _, matching = self.source(period)
        bindings = self.service_bindings(period)
        if roster is None:
            roster = reconcile_roster(bindings, self.bookings(period))
        definitions = {d.task_code: d for d in self.catalog.definitions}
        needs = []
        for binding in bindings:
            service = binding.service
            bookings = roster.bookings_by_service.get(service.service_id, ())
            unique = {(('person', b.person_id) if b.person_id else ('booking', b.assignment_id)): b
                      for b in bookings}
            need = calculate_staffing_need(
                service=service, definition=definitions[binding.task_code],
                bookings=tuple(replace(b, service_id=service.service_id) for b in unique.values()),
                condition="vrijdag" if service.starts_at.weekday() == 4 else None,
            )
            needs.append(replace(need, source_known=service.service_id not in roster.affected_ids))
        statuses = (PlanningSourceStatus("Sportlink Vrijwilligers", None if success is None else
                    datetime.fromisoformat(success["fetched_at"]), "Opgehaald" if matching else
                    "Geen gevalideerde bron voor de gekozen periode"),)
        return tuple(b.service for b in bindings), tuple(needs), (), statuses

    def bookings(self, period):
        """Validated current-period source facts for the authorized local planner."""
        return self.uow.sportlink_bookings.all() if self.source(period)[2] else ()

    def synchronize(self, *, period, client, client_id, persons, imported_at, confirmed=False, source_revision=None):
        Authorizer().require(self.identity, Permission.MANAGE_NO_SHOWS)
        current = self.uow.planning_sessions.get()
        if (current.session_id if current else None) != self.session_id:
            raise ValueError("De planningssessie is gewijzigd; open de planning opnieuw.")
        if imported_at.tzinfo is None:
            raise ValueError("Ophaaltijd vereist een tijdzone")
        window, bindings, state = booking_request(self.catalog, period, imported_at, current)
        attempt_tasks = [dict(row, status="Niet uitgevoerd") for row in state["tasks"]]
        class TrackingClient:
            def fetch_rows(self, **kwargs):
                task = next(t for t in attempt_tasks if t["task_code"] == kwargs["task_code"])
                task["status"] = "Mislukt"
                result = client.fetch_rows(**kwargs)
                task["status"] = "Geslaagd"
                return result
        try:
            signals = NoShowApplicationService(self.uow, self.identity).synchronize(
                client=TrackingClient(), client_id=client_id, bindings=bindings, persons=persons,
                imported_at=imported_at, days=window.days, weekoffset=window.weekoffset,
                task_codes=self.catalog.task_codes, period=period, refresh_state=state, catalog_overlap=True,
                confirmed=confirmed, source_revision=source_revision, planning_definitions=self.catalog.definitions, planning_catalog=self.catalog)
        except VrijwilligersFetchError as exc:
            # Client messages are fixed categories: never persist exception URLs.
            category = str(exc)
            if category.startswith("Sportlink Vrijwilligers HTTP "):
                message = "Sportlink weigert de uitvraag; controleer toegang en lokale instellingen."
            elif "connection failure" in category:
                message = "Sportlink is niet bereikbaar of antwoordt niet op tijd; probeer later opnieuw."
            elif "transport failure" in category:
                message = "De gegevensoverdracht met Sportlink is mislukt; probeer later opnieuw."
            else:
                message = "Sportlink gaf geen geldige bronrespons; de verversing is niet gepubliceerd."
            self._attempt(state, "Mislukt", message, attempt_tasks)
            return message
        if any(s.severity == "ERROR" for s in signals):
            message = "; ".join(sorted({s.message for s in signals}))
            self._attempt(state, "Mislukt", message, attempt_tasks)
            return message
        return None

    def _attempt(self, state, status, message, tasks):
        self.uow.begin_planning_write()
        session = self.uow.planning_sessions.get()
        if session is None or session.session_id != state["session_id"]:
            return
        self.uow.sportlink_bookings.save_refresh_state(
            dict(start=state["start"], end=state["end"], at=state["fetched_at"],
                 status=status, message=message, codes=state["codes"], tasks=tasks, session_id=state["session_id"]), "attempt")
        self.uow.commit()


def booking_request(catalog, period, imported_at, session=None):
    window = request_window(period, imported_at.astimezone(TZ).date())
    bindings = catalog.bindings(period)
    state = dict(session_id=session.session_id if session else None, start=period.start.isoformat(), end=period.end.isoformat(),
                 fetched_at=imported_at.isoformat(), codes=list(catalog.task_codes),
                 days=window.days, weekoffset=window.weekoffset,
                 tasks=[dict(task_code=d.task_code, description=d.service_type,
                             services=sum(b.task_code == d.task_code for b in bindings),
                             status="Geslaagd") for d in catalog.definitions if d.task_code in catalog.task_codes])
    return window, bindings, state
