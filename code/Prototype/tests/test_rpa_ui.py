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
    assert any("Sportlink-exportbestanden automatisch ophalen · Gereed" in m.value for m in page.markdown)
    assert any(e.label == "Sportlink-exportbestanden handmatig verwerken" for e in page.expander)
    assert any(m.value == "Haal alle vijf exportbestanden op. Je meldt je eenmaal aan bij Sportlink."
               for m in page.markdown)
    assert not page.button(key="rpa-start").disabled


@pytest.mark.parametrize("stamp,local", [
    ("2026-07-01T22:30:07.999999+00:00", "02-07-2026 00:30:07"),
    ("2026-12-28T22:18:49+00:00", "28-12-2026 23:18:49"),
])
def test_confirmation(monkeypatch, tmp_path, stamp, local):
    target = tmp_path / "lange map" / "Sportlink-Exports"
    counts = dict.fromkeys(EXPORT_FILENAMES, 12)
    item = dict(id="a"*32, phase="waiting", season="2026/2027", exported=stamp,
                directory=str(target), counts=counts, signals={"leden": 2})
    page = view(monkeypatch, item)
    assert "Wacht op bevestiging" in page.markdown[0].value
    assert f"Seizoen 2026/2027 · Exportmoment {local}" in page.markdown[1].value
    assert item["exported"] == stamp
    assert page.caption[0].value == "Doelmap · Sportlink-Exports"
    assert page.caption[0].proto.help == str(target)
    assert len(page.dataframe) == 1
    assert page.dataframe[0].value.to_dict("records") == [
        {"Exportbestand": name, "Records": 12, "Meldingen": 2 if k == "leden" else 0}
        for k, name in EXPORT_FILENAMES.items()]
    assert [b.label for b in page.button] == ["Publiceren", "Verwerpen"]
    assert "geladen broncontext en actieve planning blijven ongewijzigd" in page.warning[0].value


@pytest.mark.parametrize("failed", [True, False])
def test_cancel_feedback(monkeypatch, failed):
    row = dict(id="b"*32, ended="2026-12-28T22:18:49+00:00", outcome="afgebroken",
               code="CANCELLED", cleanup=["LOGOUT_FAILED"] if failed else [])
    page = view(monkeypatch, history=[row])
    assert "Beëindigd" in page.markdown[0].value
    assert "De poging is afgebroken." in page.warning[0].value
    assert ("afmelding bij Sportlink kon niet worden bevestigd" in page.warning[0].value) == failed
    assert not page.error
    assert row["cleanup"] == (["LOGOUT_FAILED"] if failed else [])
