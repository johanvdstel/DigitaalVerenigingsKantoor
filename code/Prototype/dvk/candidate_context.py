"""Operational Sportlink candidate basis and confirmed Iteration 1 filters."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from .export_metadata import ExportMetadata
from .duty_control_selection import select_population
from .football_participation import is_bond_team_player
from .planning_configuration import CLASSIFICATION_REQUIRED
from .duty_control_presenter import EXPORTS, load_duty_dashboard, present_controls, validate_season
from .model import DutyQualification, PrototypeCase
from .no_show import season_id
from .planning import PlanningPeriod
from .prioritization import prioritize_candidates
from .programma_client import ProgrammaFetchError, ProgrammaFetchStats, SportlinkProgrammaClient
from .programma_team_adapter import CkcProgrammaAdapter, LinkedProgramImportResult
from .team_linking import membership_identity
from .team_matchday import (TeamMatchdayError, validate_source_team_matchdays,
                            other_weekend_persons, plan_matchday_proposals)
from .proposals import create_assignment_proposal
from .real_data_import import RealDataImportResult
from .security import Authorizer, Permission
from .local_csv_sources import LocalCsvSourceApplicationService
from .sportlink_exports import EXPORT_FILENAMES
from .source_diagnostics import source_diagnostics
from .historical_backlog import HistoricalBacklogSource


PROGRAM_CONTEXT_ERROR = "Wedstrijdcontext niet bruikbaar: controleer de teamkoppeling en wedstrijdbronmeldingen."


class CandidateSourceError(ValueError):
    """An explicit source problem, never an apparently empty candidate list."""


@dataclass(frozen=True)
class CandidateContext:
    period: PlanningPeriod
    source_period: str
    source: RealDataImportResult
    program: LinkedProgramImportResult | None
    fetched_at: datetime
    stats: ProgrammaFetchStats
    error: str | None = None
    source_files: tuple[str, ...] = ()
    historical_backlog: HistoricalBacklogSource | None = None
    csv_loaded_at: datetime | None = None
    source_directory: Path | None = None
    metadata: ExportMetadata | None = None
    metadata_status: str = "missing"

    def __post_init__(self):
        # Re-evaluate the conserved broad error on older stored contexts too.
        if self.program is not None and self.error in (None, PROGRAM_CONTEXT_ERROR):
            error = PROGRAM_CONTEXT_ERROR if any(s.severity == "ERROR" for s in self.relevant_program_signals) else None
            object.__setattr__(self, "error", error)

    @property
    def relevant_program_signals(self):
        if self.program is None:
            return ()
        return tuple(s for s in self.program.signals if not self.program_signal_outside_period(s))

    def program_signal_outside_period(self, signal):
        if signal.dataset != "programma":
            return False
        from .programma_adapter import SportlinkProgrammaAdapter
        dates = [link.source_match_datetime for link in self.program.links
                 if link.record_key == signal.record_key]
        parser = SportlinkProgrammaAdapter(club_relation_code="")
        try:
            return bool(dates) and all(not self.period.contains(parser._parse_sportlink_datetime(raw))
                                       for raw in dates)
        except (ValueError, TypeError, AttributeError):
            return False

    @property
    def skipped_team_matches(self):
        from .programma_team_adapter import TEAM_LINK_SIGNAL_CODES
        return sum(s.severity == "WARNING" and s.code in TEAM_LINK_SIGNAL_CODES
                   for s in self.relevant_program_signals)

    @property
    def diagnostic_details(self):
        return source_diagnostics(self.source, self.program, outside_period=self.program_signal_outside_period)

    @property
    def signal_counts(self):
        signals = self.source.signals + (self.program.signals if self.program else ())
        return dict(Counter(signal.code for signal in signals))


@dataclass(frozen=True)
class CandidateProposals:
    cases: tuple
    planned: tuple
    controls: tuple
    assessments: tuple
    priorities: tuple
    explanations: tuple
    notice_controls: tuple = ()


class CandidateContextApplicationService:
    """Read-only source boundary; approval stays in ProposalDecisionApplicationService."""

    def __init__(self, identity):
        self.identity = identity
        self.authorizer = Authorizer()

    def load(self, *, period, source_period, client_id, exports=None,
             client_factory=SportlinkProgrammaClient, local_sources=None, members_text=None,
             before_programma=None, classification_csv=None):
        self.authorizer.require(self.identity, Permission.VIEW_PLANNING)
        try:
            source_period = validate_season(source_period)
        except ValueError as exc:
            raise CandidateSourceError(str(exc)) from None
        if classification_csv is None:
            raise CandidateSourceError(CLASSIFICATION_REQUIRED)
        csv_loaded_at = source_directory = metadata = None
        metadata_status = "missing"
        local_sources = local_sources if local_sources is not None else LocalCsvSourceApplicationService()
        try:
            if exports is None:
                loaded = local_sources.load() if members_text is None else local_sources.load(members_text=members_text)
                exports = loaded.exports
                csv_loaded_at = loaded.loaded_at
                source_directory = loaded.directory
                metadata, metadata_status = loaded.metadata, loaded.metadata_status
            # Reuse the existing strict CSV boundary and complete household context.
            source = load_duty_dashboard(exports, as_of=period.start,
                                         source_period=source_period, isolate_person_errors=True,
                                         classification_csv=classification_csv).source
        except (ValueError, OSError) as exc:
            raise CandidateSourceError(
                "Kandidaatbronnen niet geladen. Controleer de vijf lokale CSV-bestanden, "
                f"hun verplichte kolommen, leesbaarheid en geldige bronwaarden. {exc}"
            ) from None
        try:
            validate_source_team_matchdays(source)
        except TeamMatchdayError as exc:
            raise CandidateSourceError(str(exc)) from None
        now = datetime.now().astimezone()
        history = local_sources.historical_backlog(
            person_ids=(p.person_id for p in source.persons))
        adapter = CkcProgrammaAdapter(team_memberships=source.team_memberships)
        client = client_factory(adapter)
        if before_programma is not None:
            before_programma()
        try:
            fetched = client.fetch_rows(client_id=client_id)
        except (ProgrammaFetchError, ValueError) as exc:
            cause = {
                "invalid_response": "Sportlink gaf een ongeldige respons.",
                "transport": "De verbinding of gegevensoverdracht met Sportlink is mislukt.",
            }.get(getattr(exc, "cause", None), "De aanvraag is mislukt.")
            return CandidateContext(period, source_period, source, None, now, client.stats,
                                    f"Programma API niet beschikbaar: {cause} "
                                    "Wedstrijdcontext is onbekend; laad de kandidaatbronnen opnieuw.",
                                    tuple(EXPORT_FILENAMES.values()), history, csv_loaded_at, source_directory,
                                    metadata, metadata_status)
        program = adapter.import_rows(fetched.rows, retrieved_at=now)
        return CandidateContext(period, source_period, source, program, now, client.stats, None,
                                tuple(EXPORT_FILENAMES.values()), history, csv_loaded_at, source_directory,
                                metadata, metadata_status)

    def propose(self, context, *, service, need, planning_app, proposal_run_id):
        self.authorizer.require(self.identity, Permission.VIEW_PLANNING)
        if not need.source_known:
            raise CandidateSourceError("Kandidaten zijn geblokkeerd door een roosterafwijking.")
        if context.error or context.program is None:
            raise CandidateSourceError(context.error or "Wedstrijdcontext is niet geladen.")
        if not context.period.contains(service.starts_at):
            raise CandidateSourceError("Laad de kandidaatbronnen voor de gekozen planningsperiode opnieuw.")
        if context.source_period != season_id(service.starts_at.date()).replace("/", "-"):
            raise CandidateSourceError("Het opgegeven CSV-seizoen hoort niet bij deze dienst; controleer de urenexport.")
        source = context.source
        if source.classification_csv is None:
            raise CandidateSourceError(CLASSIFICATION_REQUIRED)
        # Orphan rows have no matched person. Keep their diagnostics in the raw
        # context, but do not interpret their CSV row number as a relation code
        # (or a missing code as a fault of every imported person).
        assessment_source = replace(source, signals=tuple(
            signal for signal in source.signals
            if signal.code not in {"MISSING_PERSON_ID", "UNMATCHED_PERSON_REFERENCE"}
        ))
        controls = assessment_source.compare_required_hours(service.starts_at.date())
        members = {member.person_id: member for member in source.memberships}
        persons = {person.person_id: person for person in source.persons}
        # Planning trusts Sportlink A, not the policy comparison or household evidence.
        # Keep policy-only date errors in controls without overruling Sportlink A.
        # All other source-error checks continue to protect reliable planning.
        def usable_for_planning(control):
            pid = control.person_id
            member = members[pid]
            if (member.status.strip().casefold() != "definitief"
                    or (member.end_date is not None and member.end_date <= service.starts_at.date())
                    or persons[pid].birth_date is None
                    or len(control.duty_records) != 1):
                return False
            if any(((signal.severity == "ERROR" and signal.code not in {
                       "INVALID_FUNCTION_DATE", "INVALID_COMMITTEE_START_DATE",
                       "INVALID_COMMITTEE_END_DATE"}) or signal.code in {
                       "UNKNOWN_PLAYING_MEMBER_VALUE", "MISSING_TEAM_TYPE",
                       "UNKNOWN_TEAM_TYPE", "UNMATCHED_TEAM_REFERENCE"})
                   and (signal.record_key is None or signal.record_key.split(":", 1)[0] == pid)
                   for signal in assessment_source.signals):
                return False
            record = control.duty_records[0]
            return (record.source_formula_matches
                    and record.registration.required_hours is not None
                    and record.registration.required_hours > 0)

        usable = tuple(control for control in controls if usable_for_planning(control))
        try:
            other_weekend = other_weekend_persons(source.team_memberships, service)
        except TeamMatchdayError as exc:
            raise CandidateSourceError(str(exc)) from None
        need, = planning_app.staffing_needs(services=(service,), source_needs=(need,))
        cases = tuple(PrototypeCase(
            f"CKC-{control.person_id}", "Actuele CKC-bronnen", persons[control.person_id],
            members[control.person_id], persons=source.persons, memberships=source.memberships,
            roles=source.roles, sportlink_duty=control.duty_records[0].registration,
            context_date=service.starts_at.date(),
            context={"duty_expectation": control.expectation, "hours_control": control},
        ) for control in usable)
        qualifications = {control.person_id: DutyQualification(
            control.person_id, True, "Sportlink geregistreerde taakplicht",
            control.person_id,
        ) for control in usable}
        matches = context.program.matches
        # Roles are retained in the source snapshot, including sessions saved
        # before this filter. Keep the Programma projection intact for other uses.
        playing_teams = {
            (membership.person_id, identity.team_id)
            for membership in source.team_memberships
            if is_bond_team_player(membership.team_type, membership.team_role, membership.playing_member)
            if (identity := membership_identity(membership)) is not None
        }
        playing_memberships = tuple(
            membership for membership in context.program.team_memberships
            if (membership.person_id, membership.team_id) in playing_teams
        )
        assessments = planning_app.assess_candidates(
            cases=cases, service=service, team_memberships=playing_memberships,
            matches=matches, today=service.starts_at.date(), duty_qualifications=qualifications,
        )
        history = context.historical_backlog
        priorities = prioritize_candidates(assessments, cases, service.starts_at.date(),
                                          history.values if history and history.available else {},
                                          apply_previous_season=bool(history and history.available),
                                          other_weekend_person_ids=other_weekend)
        by_case = {case.person.person_id: case for case in cases}
        by_assessment = {assessment.person_id: assessment for assessment in assessments}
        proposals = tuple(create_assignment_proposal(
            f"CKC-{service.service_id}-{priority.person_id}-{proposal_run_id}", service,
            by_case[priority.person_id], by_assessment[priority.person_id], priority, matches,
        ) for priority in priorities)
        member_rows = [dict(record.values) for record in source.diagnostic_records
                       if record.dataset == "leden"]
        if not member_rows:
            member_rows = [{"Rel. code": person.person_id, "Naam": person.name} for person in source.persons]
        included = {row.person_id for row in select_population(member_rows, source, service.starts_at.date())
                    if row.outcome == "Meegenomen"}
        notice_controls = tuple(control for control in controls if control.person_id in included)
        return CandidateProposals(cases, plan_matchday_proposals(proposals, need, other_weekend), controls, assessments, priorities,
                                  present_controls(source, controls).rows, notice_controls)
