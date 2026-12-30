"""Databronnen presentation using synthetic states only."""

import pytest
from streamlit.testing.v1 import AppTest

from dvk import rpa_ui
from dvk.sportlink_exports import EXPORT_FILENAMES
from test_navigation_v05 import app_at


def view(monkeypatch, item=None, history=None):
    monkeypatch.setattr(rpa_ui.state, "active", lambda: item)
    monkeypatch.setattr(rpa_ui.state, "history", lambda: history or [])
    page = AppTest.from_string("from dvk.rpa_ui import render\nrender('test')").run(timeout=10)
    assert not page.exception
    return page


@pytest.mark.parametrize("outcome", [None, "gestart", "afgebroken"])
def test_ready_and_manual_route(tmp_path, outcome):
    if outcome:
        state = rpa_ui.state
        state.finish(dict(id="a"*32, started=state.now(), phase="processing", plan={"previous": None},
                          activated=outcome == "gestart", published=outcome == "gestart"), outcome)
    page = app_at(tmp_path)
    page.button(key="nav-sources").click().run()
    assert not page.exception
    assert not any(b.key == "rpa-start" for b in page.button)
    page.button(key="nav-planning").click().run()
    assert any("vernieuwt de brongegevens automatisch" in c.value for c in page.caption)
    panel, = [e for e in page.expander if e.label == "Sportlink-exportbestanden handmatig verwerken"]
    assert not panel.proto.expanded
    assert panel.get("file_uploader")[0].key == "export-set-upload"
    assert panel.caption[0].value == (
        "Gebruik deze mogelijkheid uitsluitend wanneer automatisch ophalen via Sportlink niet mogelijk is. "
        "Selecteer de vijf handmatig verkregen exportbestanden.")
    elements = list(page.main)
    assert elements.index(panel) > elements.index(page.button(key="activate-planning"))


@pytest.mark.parametrize("stamp,local", [
    ("2026-07-01T22:30:07.999999+00:00", "02-07-2026 00:30:07"),
    ("2026-12-28T22:18:49+00:00", "28-12-2026 23:18:49"),
])
def test_confirmation(monkeypatch, tmp_path, stamp, local):
    target = tmp_path / "lange map" / "Sportlink-Exports"
    counts = dict.fromkeys(EXPORT_FILENAMES, 12)
    item = dict(id="a"*32, phase="waiting", season="2026/2027", exported=stamp,
                directory=str(target), counts=counts, signals={"leden": 2})
    page = view(monkeypatch, item, [dict(ended=stamp, id=item["id"], outcome="mislukt",
                                        code="CSV", published=True, activated=False, cleanup=[])])
    assert local in page.caption[0].value
    assert "exports gepubliceerd · planning niet gestart" in page.caption[0].value
    assert not page.button


@pytest.mark.parametrize("failed", [True, False])
def test_cancel_feedback(monkeypatch, failed):
    row = dict(id="b"*32, ended="2026-12-28T22:18:49+00:00", outcome="afgebroken",
               code="CANCELLED", cleanup=["LOGOUT_FAILED"] if failed else [])
    page = AppTest.from_string(f"from dvk.rpa_ui import result\nresult({row!r})").run()
    messages = " ".join(x.value for x in [*page.warning, *page.info])
    assert "De poging is afgebroken." in messages
    assert ("afmelding bij Sportlink kon niet worden bevestigd" in messages) == failed
    assert not page.error
    assert row["cleanup"] == (["LOGOUT_FAILED"] if failed else [])

@pytest.mark.parametrize("outcome,activated", [("gestart", True), ("mislukt", False), ("afgebroken", False)])
def test_history_scope(monkeypatch, outcome, activated):
    row = dict(id="c"*32, ended="2026-12-28T22:18:49+00:00", outcome=outcome, step="download",
               dataset="vrijwilligers_periode", activated=activated, published=activated,
               code=None if activated else "DOWNLOAD_FAILED", cleanup=[])
    caption = view(monkeypatch, history=[row]).caption[0].value
    assert ("Alle vijf exportbestanden verwerkt" in caption) == activated
    assert ("Overzicht per periode.csv · Downloaden" in caption) != activated
    assert (row["code"] or "OK") in caption and row["id"] in caption


@pytest.mark.parametrize("origin,label", [("rpa", "Automatisch"), ("manual", "Handmatig")])
def test_origin_label(monkeypatch, origin, label):
    from datetime import datetime
    from types import SimpleNamespace
    meta = SimpleNamespace(origin=origin, published_at=datetime.now().astimezone(), exported_at=None,
                           season_id=None, record_counts=dict.fromkeys(EXPORT_FILENAMES, 5))
    monkeypatch.setattr(rpa_ui, "read_export_metadata", lambda _: (meta, "verified"))
    page = AppTest.from_string("from dvk.rpa_ui import freshness; freshness()").run()
    assert f"Gepubliceerde set · {label} ·" in page.caption[0].value
    assert meta.origin == origin


@pytest.mark.parametrize("previous", [True, False])
@pytest.mark.parametrize("outcome", ["mislukt", "afgebroken"])
def test_result_only_mentions_existing_planning(previous, outcome):
    row = dict(outcome=outcome, previous=previous, cleanup=[],
               code="CANCELLED" if outcome == "afgebroken" else "PROGRAM")
    page = AppTest.from_string(f"from dvk.rpa_ui import result; result({row!r})").run()
    message = page.warning[0].value
    assert ("Je bestaande planning is behouden." in message) == previous
    assert ("De poging is afgebroken." in message) == (outcome == "afgebroken")
