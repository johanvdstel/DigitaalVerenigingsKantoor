from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TYPE_CHECKING

from .football_participation import is_bond_team_player
from .sportlink_exports import EXPORT_FILENAMES, default_export_directory, export_path, read_export_text, export_access
from contextlib import ExitStack
from .model import DutyPolicy, DutyPosition, Membership, Person, RoleAssignment, SportlinkDutyRegistration

if TYPE_CHECKING:
    from .function_classification import FunctionClassificationResult
    from .member_duty import MemberDutyExpectation
    from .hours_control import RequiredHoursControl


@dataclass(frozen=True)
class Provenance:
    source_system: str
    source_dataset: str
    source_record_key: str
    imported_at: datetime
    source_period: str | None = None
    kind: str = "SOURCE_FACT"
    source_field: str | None = None
    source_value: str | None = None
    normalized_value: str | None = None


@dataclass(frozen=True)
class DataQualitySignal:
    code: str
    severity: str
    dataset: str
    record_key: str | None
    message: str


@dataclass(frozen=True)
class FootballParticipation:
    person_id: str
    source_status: str
    bond_activity: str | None
    plays_football: bool


@dataclass(frozen=True)
class CommitteeMembership:
    person_id: str
    committee: str
    committee_role: str
    start_date: date | None = None
    end_date: date | None = None
    provenance: Provenance | None = None


@dataclass(frozen=True)
class RealTeamMembership:
    person_id: str
    team_id: str
    team_role: str | None
    playing_member: bool | None
    team_type: str | None = None
    matchday: str | None = None
    source_team_name: str | None = None


@dataclass(frozen=True)
class DutyImportRecord:
    registration: SportlinkDutyRegistration
    source_remaining_hours: int
    position: DutyPosition

    @property
    def source_formula_matches(self) -> bool:
        return self.source_remaining_hours == self.position.E


@dataclass(frozen=True)
class DiagnosticSourceRecord:
    dataset: str
    row_number: int
    person_id: str
    values: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class RealDataImportResult:
    persons: tuple[Person, ...]
    memberships: tuple[Membership, ...]
    football_participations: tuple[FootballParticipation, ...]
    roles: tuple[RoleAssignment, ...]
    committees: tuple[CommitteeMembership, ...]
    team_memberships: tuple[RealTeamMembership, ...]
    duty_records: tuple[DutyImportRecord, ...]
    provenance: tuple[Provenance, ...]
    signals: tuple[DataQualitySignal, ...]
    source_dates: tuple[tuple[str, date], ...] = ()
    membership_as_of: tuple[tuple[str, bool | None], ...] = ()
    diagnostic_records: tuple[DiagnosticSourceRecord, ...] = ()
    classification_csv: str | None = None

    @property
    def function_classification(self) -> FunctionClassificationResult:
        """Separately derived CKC rights, also used by the round-2 derivation."""
        from .function_classification import FunctionClassifier
        classifier = (FunctionClassifier() if self.classification_csv is None
                      else FunctionClassifier.from_text(self.classification_csv))
        return classifier.classify_many((*self.roles, *self.committees))

    def derive_member_duties(self, as_of: date, policy: DutyPolicy | None = None) -> tuple[MemberDutyExpectation, ...]:
        """Round-2 source-based expectation; no Sportlink hours comparison."""
        from .member_duty import derive_member_duties
        return derive_member_duties(self, as_of, policy or DutyPolicy(version="ckc-v05-round2"))

    def compare_required_hours(self, as_of: date, policy: DutyPolicy | None = None) -> tuple[RequiredHoursControl, ...]:
        """Read-only round-3 control using the source-based round-2 expectation."""
        from .hours_control import compare_required_hours
        return compare_required_hours(self, as_of, policy)


_DEFAULT_DUTY_EXPORT = object()


class SportlinkRealDataAdapter:
    """Read-only v0.4 adapter. Sportlink field names live only in this layer."""

    BIRTH_DATE_COLUMNS = ("Geb.dat.", "Geboortedatum", "Geb. dat.")

    @classmethod
    def birth_date_value(cls, row):
        # Preserve the existing precedence when an export contains multiple aliases.
        return next((value for field in cls.BIRTH_DATE_COLUMNS
                     if (value := cls.value(row, field))), "")

    REQUIRED_COLUMNS = {
        "leden": {"Rel. code", "Naam", "Lidstatus", "Lidsoort", "Status lidmaatschap"},
        "functies": {"Rel. code", "Functie"},
        "commissies": {"Rel. code", "Commissie", "Functie"},
        "vrijwilligers_periode": {"Relatiecode", "Verplichte punten", "Gecorrigeerde punten", "Voldaan", "Nog ingedeeld", "Niet ingedeeld"},
        "teams": {"Rel. code", "Team", "Teamrol", "Spelend lid"},
    }

    def load_exports(self, *, members_path=None, functions_path=None, committees_path=None,
                     duty_path=_DEFAULT_DUTY_EXPORT, teams_path=None,
                     imported_at=None, source_period=None,
                     source_dates: dict[str, date] | None = None, as_of: date | None = None,
                     previous_planning_date: date | None = None,
                     previous_source_dates: dict[str, date] | None = None,
                     isolate_person_errors: bool = False) -> RealDataImportResult:
        """Read standard local exports unless an explicit path/stream is supplied.

        Explicit duty_path=None retains the existing no-hours-import contract.
        """
        imported_at = imported_at or datetime.now(timezone.utc)
        source_dates = source_dates or {}
        previous_source_dates = previous_source_dates or {}
        membership_as_of: list[tuple[str, bool | None]] = []
        signals: list[DataQualitySignal] = []
        provenance: list[Provenance] = []
        for dataset, fetched_on in source_dates.items():
            if previous_planning_date is not None and fetched_on < previous_planning_date:
                signals.append(DataQualitySignal("SOURCE_PREDATES_PREVIOUS_PLANNING", "WARNING", dataset, None,
                                                 "Bron ouder dan vorige planning; beoordeel actualiteit"))
            if dataset in previous_source_dates and fetched_on <= previous_source_dates[dataset]:
                signals.append(DataQualitySignal("SOURCE_NOT_REFRESHED", "WARNING", dataset, None,
                                                 "Geen nieuwere ophaaldatum sinds vorige planning"))

        paths = (members_path, functions_path, committees_path, teams_path)
        directory = (default_export_directory()
                     if any(path is None for path in paths) or duty_path is _DEFAULT_DUTY_EXPORT
                     else None)

        def read(path, dataset):
            return self.read_rows(directory / EXPORT_FILENAMES[dataset] if path is None else path, dataset)

        disk_sources = [path for path in (*paths, duty_path)
                        if isinstance(path, (str, Path)) and Path(path).name in EXPORT_FILENAMES.values()]
        folders = {Path(path).parent.resolve() for path in disk_sources}
        if directory is not None:
            folders.add(directory.resolve())
        with ExitStack() as guards:
            for folder in sorted(folders):
                guards.enter_context(export_access(folder))
            member_rows = read(members_path, "leden")
            function_rows = read(functions_path, "functies")
            committee_rows = read(committees_path, "commissies")
            duty_rows = (read(None if duty_path is _DEFAULT_DUTY_EXPORT else duty_path, "vrijwilligers_periode")
                         if duty_path is not None else [])
            team_rows = read(teams_path, "teams")

        # Keep only fields needed for source diagnostics, including rejected rows.
        fields = {
            "leden": ("Rel. code", "Naam", "Lidstatus", "Afmelddatum", "Lidsoort", *self.BIRTH_DATE_COLUMNS),
            "functies": ("Rel. code", "Functie", "Begindatum", "Einddatum"),
            "commissies": ("Rel. code", "Commissie", "Functie", "Begindatum", "Einddatum"),
            "teams": ("Rel. code", "Team", "Teamsoort", "Teamrol", "Spelend lid", "Speeldag"),
            "vrijwilligers_periode": tuple(sorted(self.REQUIRED_COLUMNS["vrijwilligers_periode"])),
        }
        diagnostic_records = tuple(DiagnosticSourceRecord(dataset, index, self.value(row,
            "Relatiecode" if dataset == "vrijwilligers_periode" else "Rel. code"),
            tuple((field, row[field]) for field in fields[dataset] if field in row))
            for dataset, rows in (("leden", member_rows), ("functies", function_rows),
                                  ("commissies", committee_rows), ("teams", team_rows),
                                  ("vrijwilligers_periode", duty_rows))
            for index, row in enumerate(rows, 1))
        grouped: dict[str, list[dict[str, str]]] = {}
        for row in member_rows:
            pid = self.value(row, "Rel. code")
            if not pid:
                signals.append(DataQualitySignal("MISSING_PERSON_ID", "ERROR", "leden", None, "Ledenregel zonder Rel. code"))
                continue
            grouped.setdefault(pid, []).append(row)

        persons, memberships, football = [], [], []
        for pid, variants in grouped.items():
            if len(variants) > 1:
                signals.append(DataQualitySignal("DUPLICATE_PERSON_SOURCE_RECORD", "WARNING", "leden", pid,
                                                 f"{len(variants)} bronregels met dezelfde Rel. code"))
            identities = {(self.value(r, "Naam"), self.birth_date_value(r)) for r in variants}
            if len(identities) > 1:
                signals.append(DataQualitySignal("CONFLICTING_DUPLICATE_IDENTITY", "ERROR", "leden", pid,
                                                 "Dubbele Rel. code heeft conflicterende naam/geboortedatum"))
                continue
            status_dates = {(self.value(r, "Lidstatus"), self.value(r, "Afmelddatum")) for r in variants}
            if len(status_dates) > 1:
                signals.append(DataQualitySignal("CONFLICTING_DUPLICATE_MEMBERSHIP", "ERROR", "leden", pid,
                                                 "Dubbele Rel. code heeft conflicterende lidstatus of afmelddatum"))
                continue
            row = variants[0]
            termination = self.value(row, "Afmelddatum")
            if termination:
                try:
                    self.parse_date(termination)
                except ValueError:
                    signals.append(DataQualitySignal("INVALID_TERMINATION_DATE", "ERROR", "leden", pid,
                                                     "Ongeldige Afmelddatum"))
                    continue
            local_status = self.value(row, "Status lidmaatschap")
            activity = self.value(row, "Spelactiviteiten (bond)")
            plays = False  # B-02: only a qualifying Teams row proves bond-team participation
            try:
                birth_date = self.parse_date(self.birth_date_value(row))
            except ValueError:
                if not isolate_person_errors:
                    raise
                signals.append(DataQualitySignal("INVALID_BIRTH_DATE", "ERROR", "leden", pid,
                                                 "Ongeldige geboortedatum; persoon niet betrouwbaar te verwerken"))
                continue
            persons.append(Person(pid, self.value(row, "Naam"), birth_date,
                                  sportlink_name=self.sportlink_name(row),
                                  postal_code=self.value(row, "Postcode") or None,
                                  house_number=self.value(row, "Huisnummer") or None,
                                  house_number_addition=self.value(row, "Toevoeging") or None,
                                  parent_names=(self.value(row, "Naam ouder/verzorger 1") or None,
                                                self.value(row, "Naam ouder/verzorger 2") or None),
                                  street_name=self.value(row, "Straatnaam") or None,
                                  city=self.value(row, "Plaats") or None,
                                  contact_via_parent=self.optional_bool(self.value(row, "Contact via ouder/verzorger")),
                                  address_conflicting=len({self.address_key(r) for r in variants}) > 1,
                                  parent_data_conflicting=len({self.parent_key(r) for r in variants}) > 1))
            for field in ("Geb.dat.", "Straatnaam", "Huisnummer", "Toevoeging", "Postcode", "Plaats",
                          "Contact via ouder/verzorger", "Naam ouder/verzorger 1", "Naam ouder/verzorger 2"):
                for variant_index, variant in enumerate(variants, 1):
                    if field in variant:
                        provenance.append(self.prov("leden", f"{pid}:{variant_index}", imported_at, source_period,
                                                    source_field=field, source_value=variant[field],
                                                    normalized_value=self.value(variant, field)))
            for conflicting, code in ((persons[-1].address_conflicting, "CONFLICTING_MEMBER_ADDRESS"),
                                      (persons[-1].parent_data_conflicting, "CONFLICTING_PARENT_DATA")):
                if conflicting:
                    signals.append(DataQualitySignal(code, "WARNING", "leden", pid,
                                                     "Dubbele ledenregels bevatten tegenstrijdige brongegevens"))
            raw_status = self.value(row, "Lidstatus")
            status = raw_status.casefold()
            end_date = self.parse_date(termination)
            if status not in {"definitief", "afgemeld"}:
                signals.append(DataQualitySignal("UNKNOWN_MEMBERSHIP_STATUS", "WARNING", "leden", pid,
                                                 f"Onbekende Lidstatus: {raw_status!r}"))
            if status == "afgemeld" and end_date is None:
                signals.append(DataQualitySignal("MISSING_TERMINATION_DATE", "WARNING", "leden", pid,
                                                 "Afgemeld zonder Afmelddatum: peildatumstatus onduidelijk"))
            if as_of is not None:
                membership_as_of.append((pid, self.current_membership(raw_status, end_date, as_of)))
            if as_of is not None and status == "definitief" and end_date is not None and as_of >= end_date:
                signals.append(DataQualitySignal("MEMBERSHIP_ENDED_AS_OF", "INFO", "leden", pid,
                                                 "Afmelddatum bereikt op peildatum"))
            memberships.append(Membership(pid, raw_status, self.value(row, "Lidsoort"),
                                          end_date=end_date, plays_football=plays,
                                          recreational=local_status.lower() == "recreatief",
                                          honorary=local_status.lower() in {"erelid", "ere lid"}))
            football.append(FootballParticipation(pid, local_status, activity or None, plays))
            provenance.append(self.prov("leden", pid, imported_at, source_period))

        person_ids = {p.person_id for p in persons}
        roles: list[RoleAssignment] = []
        for i, row in enumerate(function_rows, 1):
            pid = self.value(row, "Rel. code")
            if not self.known_person(pid, person_ids, "functies", str(i), signals):
                continue
            role = self.value(row, "Functie")
            if role:
                normalized_role = self.normalize_role(role)
                role_provenance = self.prov("functies", f"{pid}:{i}", imported_at, source_period,
                                            source_field="Functie", source_value=row.get("Functie") or "",
                                            normalized_value=normalized_role)
                try:
                    start_date = self.parse_date(self.value(row, "Begindatum"))
                    end_date = self.parse_date(self.value(row, "Einddatum"))
                except ValueError:
                    signals.append(DataQualitySignal("INVALID_FUNCTION_DATE", "ERROR", "functies", f"{pid}:{i}",
                                                     "Ongeldige geldigheidsdatum functieregistratie"))
                    continue
                roles.append(RoleAssignment(pid, normalized_role, start_date, end_date,
                                            source_role=row.get("Functie") or "", provenance=role_provenance))
                provenance.append(role_provenance)
            else:
                signals.append(DataQualitySignal("UNKNOWN_FUNCTION", "WARNING", "functies", pid, "Lege functienaam"))
                provenance.append(self.prov("functies", f"{pid}:{i}", imported_at, source_period,
                                            source_field="Functie", source_value=""))

        committees: list[CommitteeMembership] = []
        for i, row in enumerate(committee_rows, 1):
            pid = self.value(row, "Rel. code")
            if not self.known_person(pid, person_ids, "commissies", str(i), signals):
                continue
            committee_start = self.value(row, "Begindatum")
            try:
                start_date = self.parse_date(committee_start)
            except ValueError:
                signals.append(DataQualitySignal("INVALID_COMMITTEE_START_DATE", "ERROR", "commissies", f"{pid}:{i}",
                                                 "Ongeldige begindatum commissieregistratie"))
                continue
            try:
                end_date = self.parse_date(self.value(row, "Einddatum"))
            except ValueError:
                signals.append(DataQualitySignal("INVALID_COMMITTEE_END_DATE", "ERROR", "commissies", f"{pid}:{i}",
                                                 "Ongeldige einddatum commissieregistratie"))
                continue
            committee_provenance = self.prov("commissies", f"{pid}:{i}", imported_at, source_period)
            committees.append(CommitteeMembership(pid, self.value(row, "Commissie"),
                                                  self.value(row, "Functie"), start_date, end_date, committee_provenance))
            provenance.append(committee_provenance)

        teams: list[RealTeamMembership] = []
        for i, row in enumerate(team_rows, 1):
            pid = self.value(row, "Rel. code")
            if not self.known_person(pid, person_ids, "teams", str(i), signals):
                continue
            team = self.value(row, "Team")
            if not team:
                signals.append(DataQualitySignal("UNMATCHED_TEAM_REFERENCE", "WARNING", "teams", f"{pid}:{i}", "Team ontbreekt"))
                continue
            playing_value = self.value(row, "Spelend lid")
            playing_member = self.optional_bool(playing_value)
            if playing_value and playing_member is None:
                signals.append(DataQualitySignal("UNKNOWN_PLAYING_MEMBER_VALUE", "WARNING", "teams", f"{pid}:{i}",
                                                 f"Onbekende waarde Spelend lid: {playing_value!r}"))
            team_type = self.value(row, "Teamsoort")
            if not team_type:
                signals.append(DataQualitySignal("MISSING_TEAM_TYPE", "WARNING", "teams", f"{pid}:{i}",
                                                 "Teamsoort ontbreekt: bondsteamdeelname niet betrouwbaar te beoordelen"))
            elif team_type.casefold() not in {"bond", "vereniging"}:
                signals.append(DataQualitySignal("UNKNOWN_TEAM_TYPE", "WARNING", "teams", f"{pid}:{i}",
                                                 f"Onbekende Teamsoort: {team_type!r}"))
            teams.append(RealTeamMembership(pid, team, self.value(row, "Teamrol") or None,
                                            playing_member, team_type or None,
                                            row.get("Speeldag"), row.get("Team")))
            provenance.append(self.prov("teams", f"{pid}:{i}", imported_at, source_period,
                                        source_field="Spelend lid", source_value=playing_value,
                                        normalized_value=None if playing_member is None else str(playing_member)))

        # Only one current Teams record satisfying all three criteria proves participation.
        qualifying_ids = {t.person_id for t in teams if is_bond_team_player(
            t.team_type, t.team_role, t.playing_member)}
        memberships = [Membership(m.person_id, m.status, m.kind, start_date=m.start_date,
                                  end_date=m.end_date, plays_football=m.person_id in qualifying_ids,
                                  recreational=m.recreational, honorary=m.honorary) for m in memberships]
        football = [FootballParticipation(f.person_id, f.source_status, f.bond_activity,
                                          f.person_id in qualifying_ids) for f in football]

        duties: list[DutyImportRecord] = []
        for i, row in enumerate(duty_rows, 1):
            pid = self.value(row, "Relatiecode")
            for field in sorted(self.REQUIRED_COLUMNS["vrijwilligers_periode"]):
                provenance.append(self.prov("vrijwilligers_periode", f"{pid}:{i}", imported_at, source_period,
                                            source_field=field, source_value=row.get(field) or "",
                                            normalized_value=self.value(row, field)))
            if not self.known_person(pid, person_ids, "vrijwilligers_periode", str(i), signals):
                continue
            try:
                record = self.parse_duty_record(row)
            except ValueError as exc:
                signals.append(DataQualitySignal("INVALID_DUTY_VALUE", "ERROR", "vrijwilligers_periode", pid, str(exc)))
                continue
            duties.append(record)
            if not record.source_formula_matches:
                signals.append(DataQualitySignal("DUTY_REMAINING_MISMATCH", "ERROR", "vrijwilligers_periode", pid,
                                                 f"Sportlink E={record.source_remaining_hours} maar A-B-C-D={record.position.E}"))

        return RealDataImportResult(tuple(persons), tuple(memberships), tuple(football), tuple(roles),
                                    tuple(committees), tuple(teams), tuple(duties), tuple(provenance), tuple(signals),
                                    tuple(sorted(source_dates.items())), tuple(membership_as_of), diagnostic_records)

    @classmethod
    def parse_duty_record(cls, row: dict[str, str]) -> DutyImportRecord:
        """Shared Sportlink A/B/C/D/E parsing; preserve source E separately."""
        a, b, c, d, source_e = (cls.required_whole_number(cls.value(row, field), field)
                              for field in ("Verplichte punten", "Gecorrigeerde punten",
                                            "Voldaan", "Nog ingedeeld", "Niet ingedeeld"))
        return DutyImportRecord(SportlinkDutyRegistration(cls.value(row, "Relatiecode"), a, b, c, d),
                                source_e, DutyPosition(a, b, c, d))

    @classmethod
    def read_rows(cls, path: str | Path | None, dataset: str) -> list[dict[str, str]]:
        if hasattr(path, "read"):
            return cls.read_rows_text(path.read().lstrip("\ufeff"), dataset)
        path = export_path(dataset, path)
        text = read_export_text(dataset, path)
        return cls.read_rows_text(text, dataset, name=path.name)

    @classmethod
    def read_rows_text(cls, text: str, dataset: str, *, name="CSV", strict=False) -> list[dict[str, str]]:
        try:
            delimiter = csv.Sniffer().sniff(text[:8192], delimiters=";,\t").delimiter
        except csv.Error:
            delimiter = ";"
        reader = csv.DictReader(text.splitlines(), delimiter=delimiter, strict=strict)
        if strict and reader.fieldnames and len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"{name}: dubbele CSV-kolomkoppen.")
        missing = cls.REQUIRED_COLUMNS[dataset] - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{name}: missing columns: {', '.join(sorted(missing))}")
        if dataset == "leden" and not (set(cls.BIRTH_DATE_COLUMNS) & set(reader.fieldnames or ())):
            raise ValueError(f"{name}: missing columns: Geb.dat. (of Geboortedatum of Geb. dat.)")
        return list(reader)

    @classmethod
    def read_volunteer_persons(cls, text: str) -> tuple[Person, ...]:
        rows = cls.read_rows_text(text.lstrip("\ufeff"), "leden")
        variants = {}
        for row in rows:
            pid = cls.value(row, "Rel. code")
            variants.setdefault(pid, set()).add(tuple(sorted(
                (key, (value or "").strip()) for key, value in row.items() if key is not None)))
        return tuple(Person(cls.value(row, "Rel. code"), cls.value(row, "Naam"),
                            sportlink_name=cls.sportlink_name(row),
                            volunteer_identity_conflicting=len(variants[cls.value(row, "Rel. code")]) > 1)
                     for row in rows if cls.value(row, "Rel. code"))

    @staticmethod
    def sportlink_name(row: dict[str, str]) -> str | None:
        """Exact CKC-confirmed form; the prefix column may have an empty value."""
        if any(key not in row for key in ("Achternaam", "Voorletter(s)", "Tussenvoegsel(s)", "Roepnaam")):
            return None
        parts = tuple((row.get(key) or "").strip() for key in
                      ("Achternaam", "Voorletter(s)", "Tussenvoegsel(s)", "Roepnaam"))
        surname, initials, prefix, familiar = parts
        if not all((surname, initials, familiar)):
            return None
        given = " ".join(part for part in (initials, prefix) if part)
        return f"{surname}, {given} ({familiar})"

    @staticmethod
    def current_membership(status: str, end_date: date | None, as_of: date) -> bool | None:
        """CKC B-03: Afmelddatum is first day without membership; unknown stays unknown."""
        if end_date is not None:
            return as_of < end_date
        if status.strip().casefold() == "definitief":
            return True
        return None

    @classmethod
    def address_key(cls, row):
        return ("".join(cls.value(row, "Postcode").upper().split()),
                cls.value(row, "Huisnummer").upper(), cls.value(row, "Toevoeging").upper())

    @classmethod
    def parent_key(cls, row):
        return tuple(sorted(cls.value(row, field) for field in
                            ("Naam ouder/verzorger 1", "Naam ouder/verzorger 2") if cls.value(row, field)))

    @staticmethod
    def _member_score(row):
        return ((row.get("Lidstatus") or "").strip().lower() != "afgemeld",
                (row.get("Status lidmaatschap") or "").strip().lower() != "oud lid")

    @staticmethod
    def normalize_role(role: str) -> str:
        cleaned = " ".join(role.strip().split())
        return cleaned

    @staticmethod
    def known_person(pid, person_ids, dataset, key, signals) -> bool:
        if not pid or pid not in person_ids:
            signals.append(DataQualitySignal("UNMATCHED_PERSON_REFERENCE", "ERROR", dataset, key,
                                             f"Rel. code {pid or '(leeg)'} niet gevonden in ledenexport"))
            return False
        return True

    @staticmethod
    def value(row: dict[str, str], column: str) -> str:
        return (row.get(column) or "").strip()

    @staticmethod
    def parse_date(value: str) -> date | None:
        if not value:
            return None
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                pass
        raise ValueError(f"Invalid date source value: {value!r}")

    @staticmethod
    def optional_bool(value: str) -> bool | None:
        normalized = value.strip().lower()
        if not normalized:
            return None
        if normalized in {"ja", "yes", "true", "1", "y"}:
            return True
        if normalized in {"nee", "no", "false", "0", "n"}:
            return False
        return None

    @staticmethod
    def required_whole_number(value: str, field_name: str) -> int:
        normalized = value.strip().replace(",", ".")
        if not normalized:
            raise ValueError(f"Ontbrekende verplichte waarde {field_name}")
        try:
            number = Decimal(normalized)
        except InvalidOperation as exc:
            raise ValueError(f"Ongeldige waarde {field_name}: {value!r}") from exc
        if not number.is_finite() or number != number.to_integral_value():
            raise ValueError(f"Verwacht geheel aantal punten/uren voor {field_name}, kreeg {value!r}")
        return int(number)

    @staticmethod
    def prov(dataset, key, imported_at, source_period, *, source_field=None, source_value=None, normalized_value=None):
        return Provenance("Sportlink", dataset, key, imported_at, source_period,
                          source_field=source_field, source_value=source_value,
                          normalized_value=normalized_value)
