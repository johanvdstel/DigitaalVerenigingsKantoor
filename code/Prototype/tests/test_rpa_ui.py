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


def test_ready_and_manual_route(tmp_path):
    page = app_at(tmp_path)
    page.button(key="nav-sources").click().run()
    assert not page.exception
    assert not any(b.key == "rpa-start" for b in page.button)
    page.button(key="nav-planning").click().run()
    assert any("vijf exports" in c.value for c in page.caption)
    assert not any(e.label == "Sportlink-exportbestanden handmatig verwerken" for e in page.expander)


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
