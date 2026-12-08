"""Single typed session record in the existing PK-protected local record store."""
import json
from datetime import date, datetime, time
from dataclasses import asdict

from ..shift_catalog import ShiftCatalog, ShiftDefinition, StaffingRule, WeeklySlot

from ..planning import PlanningPeriod
from ..planning_configuration import ConfigurationRevision
from ..planning_session import PlanningSession
from .candidate_sources import decode_sources, encode_sources

KEY = 'active-planning-session'
CANDIDATE_SOURCES_KEY = 'active-planning-candidate-sources'


class SQLitePlanningSessionRepository:
    def __init__(self, connection):
        self._connection = connection

    def configuration(self, kind):
        row = self._connection.execute(
            "SELECT payload FROM dvk_records WHERE record_id=?", (f"planning-configuration-{kind}",)
        ).fetchone()
        if row is None:
            return None
        data = json.loads(row[0])
        return ConfigurationRevision(**{**data, "catalog": _catalog(data["catalog"]),
                                         "loaded_at": datetime.fromisoformat(data["loaded_at"])})

    def save_configuration(self, revision):
        self._connection.execute("INSERT OR REPLACE INTO dvk_records VALUES (?, ?)", (
            f"planning-configuration-{revision.kind}",
            json.dumps(asdict(revision), default=lambda value: value.isoformat()),
        ))

    def get(self):
        row = self._connection.execute('SELECT payload FROM dvk_records WHERE record_id=?', (KEY,)).fetchone()
        if row is None:
            return None
        data = json.loads(row[0])
        return PlanningSession(data['session_id'], PlanningPeriod(date.fromisoformat(data['start']),
                               date.fromisoformat(data['end'])), data['source_revision'], _catalog(data.get('catalog')),
                               initial_load_pending=data.get('initial_load_pending', False))

    def save(self, session):
        payload = dict(session_id=session.session_id, start=session.period.start.isoformat(),
                       end=session.period.end.isoformat(), source_revision=session.source_revision,
                       initial_load_pending=session.initial_load_pending,
                       catalog=asdict(session.catalog) if session.catalog else None)
        self._connection.execute('INSERT OR REPLACE INTO dvk_records VALUES (?, ?)', (KEY, json.dumps(payload, default=lambda value: value.isoformat())))

    def remove(self):
        self._connection.execute('DELETE FROM dvk_records WHERE record_id=?', (KEY,))


    def candidate_sources(self, session_id):
        row = self._connection.execute('SELECT payload FROM dvk_records WHERE record_id=?',
                                       (CANDIDATE_SOURCES_KEY,)).fetchone()
        return decode_sources(row[0], session_id) if row else None

    def save_candidate_sources(self, session_id, sources):
        self._connection.execute('INSERT OR REPLACE INTO dvk_records VALUES (?, ?)',
                                 (CANDIDATE_SOURCES_KEY, encode_sources(session_id, sources)))

    def clear_candidate_sources(self):
        self._connection.execute('DELETE FROM dvk_records WHERE record_id=?', (CANDIDATE_SOURCES_KEY,))


def _catalog(data):
    if data is None:
        return None
    definitions = tuple(ShiftDefinition(**dict(d, staffing_rules=tuple(StaffingRule(**r) for r in d['staffing_rules'])))
                        for d in data['definitions'])
    slots = tuple(WeeklySlot(s['weekday'], time.fromisoformat(s['starts_at']), time.fromisoformat(s['ends_at']),
                            s['task_code'], date.fromisoformat(s['date_from']) if s.get('date_from') else None,
                            date.fromisoformat(s['date_to']) if s.get('date_to') else None) for s in data['slots'])
    return ShiftCatalog(definitions, slots)
