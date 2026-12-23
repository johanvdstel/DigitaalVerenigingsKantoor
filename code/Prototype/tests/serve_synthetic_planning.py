"""Real local Streamlit/browser probe. Sources and SQLite are synthetic and disposable.
Run: python -B tests/serve_synthetic_planning.py --members 1500 --mixed --port 8531
Optional --root points to a frozen code-only baseline for an identical comparison.
"""
import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap


@lru_cache(maxsize=4)
def synthetic_exports(count, mixed, long_names=False):
    from test_candidate_context_v05 import exports
    members = [dict(pid=f"SYNTH-{i}", born="01-01-2011" if mixed and i%3==0 else "01-01-1990",
                    team="O17-1", number=str(i+1)) for i in range(count)]
    functions = tuple({"Rel. code": f"SYNTH-{i}", "Functie": "Trainer Senioren"}
                      for i in range(0, count, 6)) if mixed else ()
    data = exports(members=members, functions=functions)
    if long_names:
        for index in range(min(count, 20)):
            name = f"Synthetisch lid SYNTH-{index};".encode()
            long_name = f"Synthetisch lid SYNTH-{index} Alexandra van den Berg en Vermeulen-de Vries;".encode()
            data["leden"] = data["leden"].replace(name, long_name)
    return data


def serve(root, count, mixed, port, historical=False, scenario="normal"):
    tests = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="dvk-browser-synthetic-") as directory:
        target = Path(directory)/"streamlit_app.py"
        body = (root/"streamlit_app.py").read_text().replace("value=_default_planning_date(datetime.now(TZ).date(), mode)", "value=date(2026,10,19)")
        body = body.replace("value=date.today()", "value=date(2026,10,19)")
        header = f"""from __future__ import annotations
import sys, time as probe_time, json as probe_json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, {str(root)!r})
sys.path.insert(0, {str(tests)!r})
import streamlit as st
from serve_synthetic_planning import synthetic_exports
from test_historical_backlog_v05 import history_text, history_row
from dvk.sportlink_exports import ExportFileError
from dvk.persistence import SQLiteDatabase
from dvk.planning_session import PlanningSessionApplicationService
from dvk.shift_catalog import load_shift_catalog as _load_catalog_file
from inspect import signature as _signature
def _probe_catalog():
    if 'folder' in _signature(_load_catalog_file).parameters:
        return _load_catalog_file(Path({str(root)!r})/'dvk'/'configuration')
    return _load_catalog_file()
load_shift_catalog = _probe_catalog
from dvk.programma_client import SportlinkProgrammaClient, ProgrammaFetchResult
from dvk.volunteer_planning import VolunteerPlanningApplicationService
from dvk.vrijwilligers_client import SportlinkVrijwilligersClient, VrijwilligersFetchResult
from test_volunteer_planning_integration_v05 import sync, PERIOD, IDENTITY
from test_programma_team_linking_v05 import row as program_row
_binding = load_shift_catalog().bindings(PERIOD)[0]
_match = program_row(thuisteam='CKC O17-1', wedstrijdcode='SYNTH-W1',
                     wedstrijddatum=_binding.service.starts_at.isoformat())
_shielded = dict(naam='Afgeschermd', datumvanaf=_binding.service.starts_at.isoformat(),
                 datumtot=_binding.service.ends_at.isoformat())
_data=synthetic_exports({count!r}, {mixed!r}, {scenario == "long"!r})
_scenario = {scenario!r}
_unlinked = program_row(thuisteam='CKC O99-9', wedstrijdcode='SYNTH-W2',
                        wedstrijddatum=_binding.service.starts_at.isoformat())
def _fetch_program(self, **kwargs):
    if _scenario == "blocked":
        raise ValueError("Synthetische programmafout")
    return ProgrammaFetchResult((_match, _unlinked) if _scenario == "partial" else (_match,))
def _read_source(dataset, explicit_path=None):
    if explicit_path is None or Path(explicit_path).name != 'Overzicht per periode vorig seizoen.csv':
        return _data[dataset].decode('utf-8-sig')
    if {historical!r}:
        return history_text([history_row(f'SYNTH-{{i}}', (i % 3) * 4) for i in range({count!r})])
    raise ExportFileError('Synthetic historical file unavailable')
if 'probe-seeded' not in st.session_state:
    _db=SQLiteDatabase(Path(__file__).with_name('dvk_v05.sqlite'))
    _db.initialize()
    with _db.unit_of_work() as _uow:
        _app=PlanningSessionApplicationService(_uow,IDENTITY)
        _session=_app.current() or _app.start(PERIOD)
    # Source seeding occurs only before initial use, never on a selection rerun.
    with _db.unit_of_work() as _uow:
        _known=VolunteerPlanningApplicationService(_uow,IDENTITY,load_shift_catalog()).source(PERIOD)[2]
    if not _known:
        assert sync(_db,load_shift_catalog(),{{_binding.task_code: [_shielded] * (7 if _scenario == "overbooked" else 2)}})[0] is None
    st.session_state.update({{'probe-seeded':True,'dvk-screen':'planning',
        'planning-resumed':_session.session_id,'planning-mode':'Periode',
        'planning-from':PERIOD.start,'planning-until':PERIOD.end}})
_probe_run=st.session_state.get('probe-run',0)+1
st.session_state['probe-run']=_probe_run
_probe_start=probe_time.perf_counter()
_probe_outcome='rerun-or-error'
"""
        body = body.replace("from __future__ import annotations", "", 1)
        wrapper = """with patch('dvk.shift_catalog.load_shift_catalog',_probe_catalog), patch('dvk.local_csv_sources.read_export_text',_read_source), patch.object(SportlinkProgrammaClient,'fetch_rows',_fetch_program), patch.object(SportlinkVrijwilligersClient,'fetch_rows',lambda self,**kwargs:VrijwilligersFetchResult(kwargs['task_code'],())):
    try:
"""
        if "def _render_sources(" in body:
            wrapper += """        if 'candidate-context' not in st.session_state and _probe_run == 1:
            from dvk.candidate_context import CandidateContextApplicationService
            from dvk.function_classification import LEGACY_CLASSIFICATION_CSV
            from dvk.planning_session import PlanningCandidateSources
            context = CandidateContextApplicationService(IDENTITY).load(
                period=PERIOD, source_period='2026-2027', client_id='synthetic', exports=_data,
                classification_csv=LEGACY_CLASSIFICATION_CSV)
            with _db.unit_of_work() as _uow:
                PlanningSessionApplicationService(_uow, IDENTITY).save_candidate_sources(
                    _session.session_id, PlanningCandidateSources(context))
"""
        footer = r"""
        _probe_outcome='completed'
    finally:
        _probe_ms=(probe_time.perf_counter()-_probe_start)*1000
        _record={'run':_probe_run,'script_ms':round(_probe_ms,2),'outcome':_probe_outcome}
        with open(str(Path(__file__).with_name('browser-runs.jsonl')),'a') as _stream:
            _stream.write(probe_json.dumps(_record)+'\n')
        if _probe_outcome=='completed':
            st.caption(f'Synthetische proef — run {_probe_run} — Python {_probe_ms:.1f} ms')
"""
        target.write_text(header + wrapper + textwrap.indent(body, "        ") + footer)
        print("Uitsluitend synthetische bronnen; tijdelijke database en timings:", directory, flush=True)
        print(f"Browser: http://127.0.0.1:{port}", flush=True)
        subprocess.run([sys.executable,"-B","-m","streamlit","run",str(target),
                        "--server.address","127.0.0.1","--server.port",str(port),
                        "--server.headless","true","--browser.gatherUsageStats","false",
                        "--server.fileWatcherType","none"],check=True, env=os.environ | {"HOME": directory, "USERPROFILE": directory, "SPORTLINK_CLIENT_ID": "synthetic-browser"})


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--members",type=int,default=250)
    parser.add_argument("--mixed",action="store_true")
    parser.add_argument("--historical",action="store_true", help="Synthetische historische CSV aansluiten")
    parser.add_argument("--port",type=int,default=8531)
    parser.add_argument("--scenario", choices=("normal", "long", "overbooked", "partial", "blocked"), default="normal")
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args()
    if args.members < 1:
        parser.error("--members moet positief zijn")
    serve(args.root.resolve(),args.members,args.mixed,args.port,args.historical,args.scenario)
