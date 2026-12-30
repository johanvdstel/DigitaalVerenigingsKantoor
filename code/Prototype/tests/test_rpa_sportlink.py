"""Simulated Clubweb controls. These tests do not attest the live DOM."""
from datetime import datetime
from unittest.mock import Mock

import pytest

from dvk import rpa_sportlink as ui
from dvk.export_contracts import rpa_columns
from dvk.sportlink_exports import EXPORT_FILENAMES


def proceed():
    pass


@pytest.fixture
def page(monkeypatch):
    page = Mock(url=ui.DASHBOARD)
    page.frames = [page]
    page.is_closed.return_value = False
    page.locator.return_value.count.return_value = 0
    page.get_by_text.return_value.filter.return_value.count.return_value = 1
    clock = iter(range(10000))
    monkeypatch.setattr(ui, "monotonic", lambda: next(clock))
    return page


def test_login_logout(page, monkeypatch):
    context = Mock(pages=[page])
    context.new_page.return_value = page
    assert ui.wait_for_login(context, proceed) is page
    page.goto.assert_called_once()
    monkeypatch.setattr(ui, "open_menu", Mock())
    link = Mock()
    monkeypatch.setattr(ui, "reachable", lambda nodes: [link])
    page.wait_for_url.side_effect = lambda *a, **kw: setattr(page, "url", "https://idm.sportlink.com/logout")
    submit, form = Mock(), Mock()
    submit.count.return_value = 1
    submit.evaluate.return_value = True
    form.count.side_effect = lambda: int(submit.click.called)
    page.locator.side_effect = lambda selector: submit if "submit" in selector else form
    page.get_by_text.return_value.filter.return_value.count.return_value = 0
    ui.logout(page)
    submit.click.assert_called_once()
    link.click.assert_called_once()
    page.wait_for_url.assert_called_once()


@pytest.mark.parametrize("case", ["timeout", "closed", "multiple", "password", "other_host"])
def test_login_guard(page, case):
    context = Mock(pages=[page])
    context.new_page.return_value = page
    if case == "closed":
        context.pages = []
    elif case == "multiple":
        context.pages = [page, page]
    elif case == "password":
        page.locator.return_value.count.return_value = 1
    elif case == "other_host":
        page.url = "https://clubweb.sportlink.com.invalid/dashboard"
    else:
        page.get_by_text.return_value.filter.return_value.count.return_value = 0
    with pytest.raises(ui.Cancelled if case == "closed" else ui.Stop):
        ui.wait_for_login(context, proceed)


@pytest.mark.parametrize("key,labels", [
    ("leden", []), ("functies", ["Functie", "Coach"]),
    ("commissies", ["Commissies (vereniging)", "Commissiefuncties (vereniging)"]),
    ("teams", ["Bondsteam", "Lokaal team", "Rol binnen team"]), ("vrijwilligers_periode", [])])
def test_routes_and_filters(page, monkeypatch, key, labels):
    monkeypatch.setattr(ui, "_home", Mock())
    ui.navigate_to_export(page, key, proceed)
    route = [c.args[0] for c in page.get_by_text.call_args_list]
    if key == "vrijwilligers_periode":
        assert route == ["Vrijwilligers", "Zoeken", "Overzicht per periode"]
    else:
        assert route == ["Personen", "Zoeken"]
        pattern = page.locator.return_value.filter.call_args.kwargs["has_text"]
        assert pattern.fullmatch("Algemeen" if key == "leden" else EXPORT_FILENAMES[key][:-4])
    widget = page.locator.return_value.filter.return_value.filter.return_value.locator.return_value
    widget.locator.return_value.count.return_value = 1
    panel = widget.locator.return_value
    options = panel.locator.return_value
    options.count.return_value = 3
    options.evaluate_all.side_effect = [False, True] * len(labels)
    page.locator.return_value.filter.reset_mock()
    ui.apply_search_filters(page, key, proceed)
    assert panel.get_by_text.return_value.click.call_count == len(labels)
    patterns = [c.kwargs["has_text"] for c in page.locator.return_value.filter.call_args_list]
    assert len(patterns) == len(labels) and all(p.fullmatch(s) for p, s in zip(patterns, labels))


def test_filter_not_applied(page):
    widget = page.locator.return_value.filter.return_value.filter.return_value.locator.return_value
    widget.locator.return_value.count.return_value = 1
    options = widget.locator.return_value.locator.return_value
    options.count.return_value = 2
    options.evaluate_all.return_value = False
    with pytest.raises(ui.Stop, match="FILTER_NOT_CONFIRMED"):
        ui.apply_search_filters(page, "teams", proceed)


class Box:
    def __init__(self, label, checked=True, disabled=False):
        self.label, self.checked, self.disabled = label, checked, disabled
        self.changes = []

    def locator(self, selector):
        assert selector == "label:has(input[type=checkbox])"
        return self

    def click(self):
        self.set_checked(not self.checked)

    def set_checked(self, value):
        assert not self.disabled
        self.changes.append(value)
        self.checked = value


def dialog(boxes):
    panel = Mock()
    panel.is_visible.return_value = False
    panel.locator.return_value.count.return_value = 0
    rows = panel.locator.return_value
    rows.evaluate_all.side_effect = lambda script: [
        [box.label, box.checked, box.disabled] if box else None for box in boxes]
    rows.nth.side_effect = boxes.__getitem__
    panel.locator.return_value.filter.return_value.count.return_value = 1
    return panel


@pytest.mark.parametrize("key", EXPORT_FILENAMES)
def test_real_state_rechecked_for_every_selection(key):
    wanted = [Box(label, False) for label in reversed(rpa_columns(key))]
    unwanted, fixed = Box("optional"), Box("fixed", disabled=True)
    panel = dialog(wanted + [unwanted, fixed])
    stats = ui.configure_export_columns(panel, key, proceed)
    assert stats == dict(required=len(wanted), added=len(wanted), removed=1, fixed_extra=1)
    assert all(b.checked and b.changes == [True] for b in wanted)
    assert unwanted.changes == [False] and fixed.checked and not fixed.changes
    stats = ui.configure_export_columns(panel, key, proceed)
    assert stats["added"] == stats["removed"] == 0
    assert all(b.changes == [True] for b in wanted)


@pytest.mark.parametrize("case", ["missing", "ambiguous", "disabled", "ignored", "virtual", "extra"])
def test_unprovable_column_state_stops(case):
    boxes = [Box(label) for label in rpa_columns("teams")]
    panel = dialog(boxes)
    if case == "missing":
        boxes.pop()
    elif case == "ambiguous":
        boxes.append(boxes[0])
    elif case == "virtual":
        panel.locator.return_value.count.return_value = 1
    elif case == "extra":
        boxes.append(Box("optional"))
        boxes[-1].set_checked = Mock()
    else:
        boxes[0].checked = False
        boxes[0].disabled = case == "disabled"
        boxes[0].set_checked = Mock()
    with pytest.raises(ui.Stop):
        ui.configure_export_columns(panel, "teams", proceed)


@pytest.mark.parametrize("mode", ["correct", "change", "wrong_boundary", "ignored"])
def test_season_reads_all_three_fields(page, monkeypatch, mode):
    year = int(ui.season_id(datetime.now(ui.TZ).date())[:4])
    period = f"01-07-{year} 30-06-{year+1}"
    values = {"Periode": period if mode == "correct" else "previous",
              "Datum vanaf": f"1 jul {year}", "Datum t/m": f"30-06-{year+1}"}
    fields = {k: Mock() for k in values}
    for key, field in fields.items():
        field.evaluate.side_effect = lambda script, key=key: "SELECT" if script == "e => e.tagName" else values[key]
    if mode != "ignored":
        fields["Periode"].select_option.side_effect = lambda label: values.update(Periode=label)
    if mode == "wrong_boundary":
        values["Datum t/m"] = "invalid"
    monkeypatch.setattr(ui, "_field", lambda page, label: fields[label])
    if mode in ("wrong_boundary", "ignored"):
        with pytest.raises(ui.Stop, match="SEASON_NOT_CONFIRMED"):
            ui.confirm_current_season(page, proceed)
    else:
        result = ui.confirm_current_season(page, proceed)
        assert result.start == ui.date(year, 7, 1) and result.end == ui.date(year+1, 6, 30)
        assert fields["Periode"].select_option.call_count == (mode == "change")


@pytest.mark.parametrize("mode", ["direct", "csv", "button", "missing", "multiple", "failed",
                                  "incomplete", "unknown", "changed", "early", "cancel", "ambiguous"])
def test_download_flow(page, tmp_path, monkeypatch, mode):
    received, events = [], []
    tmp_path = tmp_path / "downloads"
    tmp_path.mkdir()
    path = tmp_path / "guid"
    item = Mock(suggested_filename="export-2026-07-01.csv")
    item.failure.return_value = "failed" if mode == "failed" else None
    item.path.return_value = path.resolve()
    panel = dialog([Box(label) for label in rpa_columns("leden")])
    confirm = panel.locator.return_value.filter.return_value
    page.evaluate.return_value = [] if mode == "unknown" else [0]
    if mode == "changed":
        page.evaluate.side_effect = [[0], [1]]
    if mode == "ambiguous":
        page.evaluate.return_value = [0, 1]

    def receive():
        if mode != "early":
            assert "columns_verified" in events
        received.append(item)
        if mode == "multiple":
            received.append(item)
        if mode != "incomplete":
            path.write_bytes(b"synthetic")

    trigger, export, option = Mock(), Mock(), Mock()
    if mode == "early":
        trigger.click.side_effect = receive
    if mode == "direct":
        export.click.side_effect = receive
    elif mode not in ("missing", "csv"):
        option.click.side_effect = receive
    monkeypatch.setattr(ui, "_buttons", lambda p, pattern: trigger if pattern == ui.COLUMN_BUTTON else None)
    monkeypatch.setattr(ui, "_panel", lambda p: panel if trigger.click.called else None)
    monkeypatch.setattr(ui, "controls", lambda *args: [export] if len(args) > 1 else [Mock()])
    monkeypatch.setattr(ui, "_download_button", lambda p: None if mode == "csv" else option)

    def checkpoint():
        if mode == "cancel" and "columns" in events:
            raise ui.Cancelled()

    def run():
        return ui.download_export(page, "leden", tmp_path, received, 1, checkpoint,
                                  lambda step, **kw: events.append(step))

    if mode == "button":
        result = run()
        assert result.count == 0 and result.data == b"synthetic"
        assert result.completed_at.tzinfo == ui.TZ
        item.delete.assert_called_once()
        confirm.click.assert_called_once()
        export.click.assert_called_once()
        option.click.assert_called_once()
        assert events == ["columns", "columns_verified", "download"]
    else:
        with pytest.raises(ui.Cancelled if mode == "cancel" else ui.Stop):
            run()
        if mode in ("unknown", "changed", "early", "cancel", "ambiguous"):
            confirm.click.assert_not_called()


def test_missing_column_control_cannot_start_download(page, monkeypatch):
    monkeypatch.setattr(ui, "_buttons", lambda p, pattern: None)
    with pytest.raises(ui.Stop, match="NO_COLUMN_CONTROL"):
        ui._open_columns(page, proceed)


@pytest.mark.parametrize("case", ["missing", "ambiguous", "still_open"])
def test_failed_apply_never_confirms_selection(page, monkeypatch, case):
    panel = dialog([Box(label) for label in rpa_columns("leden")])
    monkeypatch.setattr(ui, "_open_columns", lambda *args: panel)
    confirm = panel.locator.return_value.filter.return_value
    confirm.count.return_value = {"missing": 0, "ambiguous": 2, "still_open": 1}[case]
    panel.is_visible.return_value = True
    report = Mock()
    with pytest.raises(ui.Stop, match="COLUMNS_NOT_APPLIED|UNKNOWN_CONFIRMATION"):
        ui._personalize(page, "leden", proceed, report)
    report.assert_not_called()
    assert confirm.click.call_count == int(case == "still_open")


def test_cancel_while_waiting_for_download(page, monkeypatch):
    monkeypatch.setattr(ui, "controls", lambda *args: [Mock()])
    monkeypatch.setattr(ui, "_download_button", lambda p: Mock())
    check = Mock(side_effect=[None, ui.Cancelled()])
    with pytest.raises(ui.Cancelled):
        ui._export_table(page, check, proceed, [], 1)
    page.wait_for_timeout.assert_called_once()


def test_cancel_during_login(page):
    page.url = "https://club.sportlink.com/"
    context = Mock(pages=[page])
    context.new_page.return_value = page
    with pytest.raises(ui.Cancelled):
        ui.wait_for_login(context, Mock(side_effect=[None, ui.Cancelled()]))
    page.wait_for_timeout.assert_called_once()


@pytest.mark.parametrize("birth", ui.BIRTH_DATE_COLUMNS)
def test_column_body_ignores_spacer_and_normalizes_birth_date(birth):
    panel = dialog([None, Box(birth), Box("Naam")])
    assert set(ui._column_state(panel)) == {"Geb.dat.", "Naam"}
    panel.locator.assert_called_with('table[aria-label="Personaliseren kolommen"] > tbody > tr')


def test_conflicting_birth_date_labels_stop():
    with pytest.raises(ui.Stop, match="AMBIGUOUS_COLUMN"):
        ui._column_state(dialog([Box("Geb.dat."), Box("Geb. dat.")]))


def test_reordered_rows_reacquired():
    boxes = [Box(label, False) for label in rpa_columns("functies")]
    for box in boxes:
        original = box.click

        def reorder(click=original):
            click()
            boxes.reverse()

        box.click = reorder
    assert ui.configure_export_columns(dialog(boxes), "functies", proceed)["added"] == 3
    assert all(box.checked for box in boxes)


@pytest.mark.parametrize("case", ["wrong_origin", "unknown_form", "still_logged_in", "login"])
def test_logout_requires_identity_login_form(page, monkeypatch, case):
    monkeypatch.setattr(ui, "_home", Mock())
    monkeypatch.setattr(ui, "reachable", lambda nodes: [Mock()])
    page.wait_for_url.side_effect = lambda *a, **kw: setattr(
        page, "url", "https://idm.sportlink.com.invalid/" if case == "wrong_origin"
        else "https://idm.sportlink.com/logout")
    submit, form = Mock(), Mock()
    submit.count.return_value = 1
    submit.evaluate.return_value = case == "still_logged_in"
    form.count.side_effect = lambda: int(case == "login" and not ui.club(page))
    page.locator.side_effect = lambda selector: submit if "submit" in selector else form
    page.get_by_text.return_value.filter.return_value.count.return_value = 0
    if case == "login":
        ui.logout(page)
    else:
        with pytest.raises(ui.Stop, match="LOGOUT_FAILED"):
            ui.logout(page)
    assert submit.click.call_count == int(case == "still_logged_in")


def test_logout_waits_for_redirect_after_confirmation(page, monkeypatch):
    monkeypatch.setattr(ui, "_home", Mock())
    monkeypatch.setattr(ui, "reachable", lambda nodes: [Mock()])
    page.wait_for_url.side_effect = lambda *a, **kw: setattr(page, "url", "https://idm.sportlink.com/logout")
    submit, form = Mock(), Mock()
    submit.count.return_value = 1
    submit.evaluate.return_value = True
    submit.click.side_effect = lambda: setattr(page, "url", "https://club.sportlink.com/")
    form.count.side_effect = lambda: int(page.url == "https://idm.sportlink.com/login")
    page.locator.side_effect = lambda selector: submit if "submit" in selector else form
    page.get_by_text.return_value.filter.return_value.count.return_value = 0

    def redirect(ms):
        if page.wait_for_timeout.call_count == 2:
            page.url = "https://idm.sportlink.com/login"

    page.wait_for_timeout.side_effect = redirect
    ui.logout(page)
    submit.click.assert_called_once()
    assert page.wait_for_timeout.call_count == 2


@pytest.mark.parametrize("key", [key for key in EXPORT_FILENAMES if key != "leden"])
@pytest.mark.parametrize("case", ["ok", "stuck", "no_save", "duplicate_apply"])
def test_dropdown_apply_then_save(page, key, case, monkeypatch):
    labels = rpa_columns(key)
    boxes = [Box(label, label != labels[0]) for label in labels] + [Box("extra")]
    panel = dialog(boxes)
    rows = panel.locator.return_value
    arrow, options, buttons, apply, save = (Mock() for _ in range(5))
    arrow.count.return_value = 1
    fields = arrow.locator.return_value.locator.return_value
    fields.count.return_value = 3
    actions = []
    fields.nth.return_value.click.side_effect = lambda: actions.append("open")
    options.count.side_effect = lambda: len(boxes) if "apply" not in actions or case == "stuck" else 0
    apply.count.return_value = 2 if case == "duplicate_apply" else 1
    save.count.return_value = 0 if case == "no_save" else 1
    apply.click.side_effect = lambda: actions.append("apply")
    save.click.side_effect = lambda: actions.append("save")
    buttons.filter.side_effect = lambda has_text: apply if has_text.fullmatch("Pas toe") else save
    panel.locator.side_effect = lambda selector: {
        ".ICON-DROPDOWN": arrow, "li input[type=checkbox]": options,
        "footer button:visible": buttons,
    }.get(selector, rows)
    monkeypatch.setattr(ui, "_open_columns", lambda *args: panel)
    report = Mock()
    if case == "ok":
        ui._personalize(page, key, proceed, report)
        assert actions == ["open", "apply", "save"]
        assert [box.changes for box in boxes] == [[True]] + [[]] * (len(labels) - 1) + [[False]]
        report.assert_called_once_with("columns_verified", required=len(labels), added=1,
                                       removed=1, fixed_extra=0)
    else:
        with pytest.raises(ui.Stop, match="COLUMN_LIST_OPEN|UNKNOWN_CONFIRMATION"):
            ui._personalize(page, key, proceed, report)
        save.click.assert_not_called()
        report.assert_not_called()


@pytest.mark.parametrize("title, count", [(False, 1), (True, 1), (True, 2)])
def test_download_requires_export_title_and_unique_footer_button(page, monkeypatch, title, count):
    footer = Mock()
    page.locator.return_value.filter.return_value.all.return_value = [footer]
    footer.locator.return_value.get_by_text.return_value.count.return_value = int(title)
    buttons = [Mock() for _ in range(count)]
    monkeypatch.setattr(ui, "reachable", lambda locator: buttons)
    if count > 1:
        with pytest.raises(ui.Stop, match="AMBIGUOUS_CONTROL"):
            ui._download_button(page)
    else:
        assert ui._download_button(page) is (buttons[0] if title else None)
