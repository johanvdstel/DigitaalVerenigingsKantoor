"""Presentation contracts for the existing planning dashboard."""
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from dvk.planner_presenter import sorted_roster
from dvk.planning_session import TZ
from test_e9b_functional import app_module


def row(identifier, kind, day, hour, *, maximum=3, sportlink=0, temporary=0):
    return SimpleNamespace(
        service_id=identifier, service_type=kind, starts_at=datetime(*day, hour, tzinfo=TZ),
        maximum_staff=maximum, source_occupancy=sportlink, temporary_occupancy=temporary,
        remaining_capacity=max(0, maximum - sportlink - temporary),
    )


def test_sorting_groups_by_date_then_service_time_and_stable_identity(app_module):
    dec31, jan1 = (2026, 12, 31), (2027, 1, 1)
    rows = [row("new", "Bar", jan1, 9), row("b", "bar", dec31, 14),
            row("a", "Bar", dec31, 14), row("earlier", "bar", dec31, 12),
            row("other", "Keuken", dec31, 10)]
    assert [entry.service_id for entry in sorted_roster(rows)] == ["earlier", "a", "b", "other", "new"]
    assert app_module._datum_met_dag(date(*dec31), full_date=True) == "Do 31-12-2026"
    assert app_module._datum_met_dag(date(*jan1), full_date=True) == "Vr 01-01-2027"


@pytest.mark.parametrize("maximum,known,sportlink,expected,icon", [
    (39, True, 40, "Sportlink 39 (61%)", True),
    (39, True, 38, "Sportlink 38 (59%)", False),
    (0, True, 1, "nul capaciteit", True),
    (0, True, 0, "nul capaciteit", False),
    (39, False, 0, "bezetting onbekend", False),
])
def test_capacity_legend_uses_graphical_values_with_inline_overbooking_detail(
        app_module, maximum, known, sportlink, expected, icon):
    first = row("first", "Bar", (2026, 12, 31), 10, maximum=maximum, sportlink=sportlink)
    second = row("second", "Bar", (2026, 12, 31), 11, maximum=25 if maximum else 0)
    fake = Mock()
    columns = [Mock() for _ in range(5)]
    fake.columns.return_value = columns
    with patch.object(app_module, "st", fake):
        app_module._render_capacity((first, second), known)
    columns[2].metric.assert_called_once_with("Ingeroosterd in Sportlink", sportlink if known else "Onbekend")
    fake.warning.assert_not_called()
    if known:
        html = fake.html.call_args.args[0]
        assert expected in html
        assert ('aria-label="Toelichting overbezetting"' in html) == icon
    else:
        fake.html.assert_not_called()
        assert expected in fake.caption.call_args.args[0]
