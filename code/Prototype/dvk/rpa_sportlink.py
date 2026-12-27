"""Synchronous Clubweb interactions. Browser objects are supplied by rpa_export."""
from dataclasses import dataclass
from datetime import date, datetime
import re
from time import monotonic
from urllib.parse import urlsplit

from .export_contracts import rpa_columns
from .no_show import TZ, season_id
from .sportlink_exports import EXPORT_FILENAMES


class Stop(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Season:
    id: str
    start: date
    end: date


@dataclass(frozen=True)
class Download:
    count: int
    data: bytes
    completed_at: datetime
    filename_count: int | None = None


FILTERS = {
    "leden": (),
    "functies": ("Functie", "Coach"),
    "commissies": ("Commissies (vereniging)", "Commissiefuncties (vereniging)"),
    "teams": ("Bondsteam", "Lokaal team", "Rol binnen team"),
    "vrijwilligers_periode": (),
}
DASHBOARD = "https://clubweb.sportlink.com/dashboard"


def club(tab):
    url = urlsplit(tab.url)
    return url.scheme == "https" and url.netloc == "clubweb.sportlink.com"


def check_session(page):
    if page.is_closed():
        raise Cancelled()
    if not club(page) or page.locator("input[type=password]:visible").count():
        raise Stop("SESSION_LOST")


def wait_for_login(context, checkpoint):
    page = context.new_page()
    try:
        page.goto("https://club.sportlink.com/", wait_until="domcontentloaded", timeout=30000)
    except Exception:
        if not context.pages:
            raise Cancelled() from None
        raise
    deadline = monotonic() + 300
    while monotonic() < deadline:
        checkpoint()
        pages = context.pages
        if not pages:
            raise Cancelled()
        dashboards = [p for p in pages if club(p) and urlsplit(p.url).path.rstrip("/") == "/dashboard"]
        if len(dashboards) > 1:
            raise Stop("AMBIGUOUS_DASHBOARD")
        if dashboards:
            page = dashboards[0]
            if page.get_by_text("Mijn taken", exact=True).filter(visible=True).count() == 1:
                check_session(page)
                return page
        pages[0].wait_for_timeout(200)
    raise Stop("LOGIN_TIMEOUT")


def _wait(page, checkpoint, probe, error, seconds=12):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        checkpoint()
        check_session(page)
        value = probe()
        if value is not None:
            return value
        page.wait_for_timeout(150)
    raise Stop(error)


def _one(options):
    if len(options) > 1:
        raise Stop("AMBIGUOUS_CONTROL")
    return options[0] if options else None


def reachable(locator):
    indices = locator.evaluate_all("""nodes => nodes.flatMap((node,i) => {
        const r = node.getBoundingClientRect();
        const top = document.elementFromPoint(r.left+r.width/2, r.top+r.height/2);
        return top && node.contains(top) ? [i] : [];
    })""")
    return [locator.nth(i) for i in indices]


def menu(page):
    named = reachable(page.get_by_role('button',name=re.compile('menu|navigatie',re.I)))
    if len(named) > 1:
        raise Stop("AMBIGUOUS_CONTROL")
    if len(named) == 1:
        return named
    # Find the icon control immediately left of the dashboard title in the same bar.
    return page.evaluate_handle("""() => {
        const visible = el => {
            const r=el.getBoundingClientRect();
            return r.width>0 && r.height>0 && el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        };
        const titles = [...document.querySelectorAll('body *')].filter(e =>
            e.textContent.trim()==='Mijn overzicht' && visible(e));
        const title=titles.at(-1);
        if (!title) return null;
        const t=title.getBoundingClientRect();
        for(let bar=title.parentElement;bar && bar!==document.body;bar=bar.parentElement){
            const r=bar.getBoundingClientRect();
            if(r.height>innerHeight/4) break;
            const objects=[...bar.querySelectorAll('*')].filter(e=>{
                const b=e.getBoundingClientRect();
                return b.right<=t.left+1 && b.width<=r.height*2 && b.top<=t.top+t.height/2 &&
                  b.bottom>=t.top+t.height/2 && visible(e) &&
                  (e.matches('button,[role=button],svg,i,ion-icon,mat-icon,fa-icon') || getComputedStyle(e).cursor==='pointer')
                  && /^(menu|☰)?$/i.test(e.textContent.trim());
            });
            const outer=objects.filter(e=>!objects.some(other=>other!==e && other.contains(e)));
            if(outer.length===1) return outer[0];
        }
        return null;
    }""").as_element()


def open_menu(page):
    result = menu(page)
    if not result:
        result = page.evaluate_handle('''() => {
            const title = [...document.querySelectorAll('*')].filter(e => e.textContent.trim()==='Mijn overzicht' && e.getBoundingClientRect().width>0).at(-1);
            if(!title) return null;
            const t=title.getBoundingClientRect();
            const icons=[...document.querySelectorAll('svg,i,button,[role=button],ion-icon,mat-icon,fa-icon,[class*="menu" i]')].filter(e=>{
                const b=e.getBoundingClientRect();
                return b.width>0 && b.height>0 && b.right<=t.left && b.top<=t.top+t.height/2 && b.bottom>=t.top+t.height/2 && e.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)) && /^(menu|☰)?$/i.test(e.textContent.trim());
            });
            const outer=icons.filter(e=>!icons.some(o=>o!==e && o.contains(e)));
            return outer.length===1 ? outer[0] : null;
        }''').as_element()
    if not result:
        raise Stop('MENU_UNAVAILABLE')
    (result[0] if isinstance(result,list) else result).click()


def controls(page, export=False):
    found = []
    for frame in page.frames:
        if not club(frame):
            continue
        if export:
            label = re.compile(r'\b(?:export(?:eren)?|csv|download(?:en)?)\b',re.I)
            candidates = frame.get_by_role('button',name=label).or_(frame.get_by_role('link',name=label)).or_(
                frame.locator('[title*="export" i], [aria-label*="export" i], [title*="csv" i]'))
        else:
            pattern = re.compile(r'^(?:zoek(?:en)?|personen zoeken|zoek personen|lid zoeken|leden zoeken|search)(?:\s*\(.*\))?$',re.I)
            candidates = frame.get_by_role('button',name=pattern).or_(
                frame.locator('button,[role=button],input[type=submit],[title],[aria-label]').filter(has_text=pattern)
            ).or_(frame.locator('[title="Zoeken" i],[aria-label="Zoeken" i],[title="Zoek" i],[aria-label="Zoek" i]'))
        found.extend(reachable(candidates.filter(visible=True)))
    return found


def _home(page):
    check_session(page)
    page.goto(DASHBOARD, wait_until="domcontentloaded")
    page.get_by_text("Mijn taken", exact=True).filter(visible=True).wait_for()
    check_session(page)
    open_menu(page)


def navigate_to_export(page, key, checkpoint):
    _home(page)
    hours = key == "vrijwilligers_periode"
    for label in ("Vrijwilligers" if hours else "Personen", "Zoeken",
                  "Algemeen" if key == "leden" else EXPORT_FILENAMES[key][:-4]):
        checkpoint()
        check_session(page)
        if label in ("Commissies", "Teams", "Functies", "Algemeen"):
            control = page.locator("button").filter(has_text=re.compile("^" + label + "$"))
        else:
            control = page.get_by_text(label, exact=True)
        control.filter(visible=True).click()


def apply_search_filters(page, key, checkpoint):
    for label in FILTERS[key]:
        checkpoint()
        check_session(page)
        field = page.locator("label").filter(
            has_text=re.compile(r"^" + re.escape(label) + r"\s*:?$", re.I)).filter(visible=True)
        field.wait_for()
        widget = field.locator("../..")
        if widget.locator(".ICON-DROPDOWN").count() != 1:
            raise Stop("UNKNOWN_FILTER")
        widget.locator(":scope > div").nth(1).click()
        panel = widget.locator("../..")
        options = panel.locator("li input[type=checkbox]")
        options.first.wait_for(state="attached")
        size = options.count()

        def selected():
            if size and size == options.count() and options.evaluate_all("ns => ns.every(n => n.checked)"):
                return True
            return None

        if not selected():
            panel.get_by_text("Selecteer alles", exact=True).click()
        _wait(page, checkpoint, selected, "FILTER_NOT_CONFIRMED", 4)
        panel.locator("button:has(.ICON-CHECK)").click()
        options.first.wait_for(state="hidden")


def _field(page, label):
    pattern = re.compile("^" + re.escape(label) + r"\s*[:*]?$", re.I)
    control = page.get_by_label(pattern).filter(visible=True)
    if control.count() == 1:
        return control
    node = page.get_by_text(pattern).filter(visible=True)
    node.wait_for()
    for _ in range(4):
        node = node.locator("..")
        controls = node.locator("select,ng-select,mat-select,p-multiselect,ion-select,"
                                "[role=combobox],input:not([type=hidden]),button").filter(visible=True)
        if controls.count() == 1:
            return controls
        if controls.count() > 1:
            break
    raise Stop("UNKNOWN_SEASON_CONTROL")


def _value(field):
    return (field.evaluate("e => e.tagName==='SELECT' ? e.selectedOptions[0]?.text : "
                           "(e.value || e.innerText)") or "").strip()


def _date_matches(value, day):
    short = f"{day.day} {'jul' if day.month == 7 else 'jun'} {day.year}"
    return value.lower() == short or value in {day.strftime(fmt) for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d")}


def confirm_current_season(page, checkpoint):
    checkpoint()
    check_session(page)
    current = season_id(datetime.now(TZ).date())
    year = int(current[:4])
    season = Season(current, date(year, 7, 1), date(year + 1, 6, 30))
    expected = f"{season.start:%d-%m-%Y} {season.end:%d-%m-%Y}"
    period = _field(page, "Periode")
    if _value(period) != expected:
        # Correction controls are assumptions pending the supervised Clubweb trial.
        if period.evaluate("e => e.tagName") == "SELECT":
            period.select_option(label=expected)
        else:
            period.click()
            page.get_by_role("option", name=expected, exact=True).filter(visible=True).click()

    def confirmed():
        if (_value(_field(page, "Periode")) == expected
                and _date_matches(_value(_field(page, "Datum vanaf")), season.start)
                and _date_matches(_value(_field(page, "Datum t/m")), season.end)):
            return season
        return None

    return _wait(page, checkpoint, confirmed, "SEASON_NOT_CONFIRMED")


def logout(page):
    _home(page)
    button = _wait(page, lambda: None, lambda: _one(reachable(
        page.get_by_text("Uitloggen", exact=True))), "LOGOUT_FAILED")
    button.click()
    page.wait_for_url(re.compile(r"^https://(?:idm|club)\.sportlink\.com/"),
                      timeout=20000, wait_until="commit")


# Clubweb column-panel assumptions, pending A4.4.3c. Only a complete, labelled
# native checkbox list is supported. Never infer the selection from CSV headers.
COLUMN_BUTTON = re.compile(r"^(?:export)?kolommen(?: kiezen| selecteren)?$", re.I)
COLUMN_PANEL = '[role=dialog]:visible, dialog:visible, [role=group][aria-label*="kolommen" i]:visible'


def _panel(page):
    panels = []
    for frame in page.frames:
        if club(frame):
            panels.extend(frame.locator(COLUMN_PANEL).filter(
                has=frame.locator('input[type=checkbox]')).all())
    return _one(panels)


def _column_state(panel):
    if panel.locator('[aria-busy=true], [aria-setsize], [role=checkbox]:not(input), '
                     'cdk-virtual-scroll-viewport, [data-virtualized=true]').count():
        raise Stop("INCOMPLETE_COLUMNS")
    state = {}
    for box in panel.locator("input[type=checkbox]").all():
        label, mixed = box.evaluate("""e => [
            (e.getAttribute('aria-label') || (e.labels.length === 1 && e.labels[0].innerText) || '').trim(),
            e.indeterminate]""")
        if not label or mixed or label in state:
            raise Stop("AMBIGUOUS_COLUMN")
        state[label] = (box.is_checked(), box.is_disabled(), box)
    return state


def configure_export_columns(panel, key, checkpoint):
    wanted = set(rpa_columns(key))
    initial = _column_state(panel)
    if not wanted.issubset(initial):
        raise Stop("MISSING_COLUMN")
    added = removed = fixed = 0
    for name, (checked, disabled, _) in initial.items():
        checkpoint()
        desired = name in wanted
        if disabled:
            if desired and not checked:
                raise Stop("COLUMN_DISABLED")
            fixed += int(checked and not desired)
        elif checked != desired:
            # Reacquire by label after each possible DOM reorder.
            current = _column_state(panel)
            if current.keys() != initial.keys() or current[name][1]:
                raise Stop("COLUMN_LIST_CHANGED")
            current[name][2].set_checked(desired)
            added += int(desired)
            removed += int(not desired)

    checkpoint()
    final = _column_state(panel)
    if final.keys() != initial.keys():
        raise Stop("COLUMN_LIST_CHANGED")
    for name, (checked, disabled, _) in final.items():
        if disabled != initial[name][1] or checked != (initial[name][0] if disabled else name in wanted):
            raise Stop("COLUMNS_NOT_CONFIRMED")
    return dict(required=len(wanted), added=added, removed=removed, fixed_extra=fixed)


def _totals(page):
    values = [value for frame in page.frames if club(frame) for value in frame.evaluate(
        r"""() => Array.from(document.body.innerText.matchAll(
          /(?:^|\s)(\d{1,3}(?:\.\d{3})+|\d+)\s+(?:persoon|personen)\s+gevonden\b/gi),
          m => Number(m[1].replaceAll('.', '')))""")]
    return _one(values)


def _buttons(page, pattern):
    matches = []
    for frame in page.frames:
        if club(frame):
            nodes = frame.get_by_role("button", name=pattern)
            for role in ("link", "menuitem"):
                nodes = nodes.or_(frame.get_by_role(role, name=pattern))
            matches.extend(reachable(nodes.filter(visible=True)))
    return _one(matches)


CSV = re.compile(r"^(?:export(?:eren)? (?:als )?)?csv$", re.I)
DOWNLOAD = re.compile(r"^download(?:en)?(?: (?:csv|bestand))?$", re.I)


def _open_columns(page, checkpoint):
    # Either the results screen exposes a column editor, or Export opens it.
    checkpoint()
    existing = _panel(page)
    if existing is not None:
        return existing, False, False
    editor = _buttons(page, COLUMN_BUTTON)
    trigger = editor or _buttons(page, re.compile(r"^export(?:eren)?$", re.I))
    if trigger is None:
        raise Stop("NO_EXPORT_CONTROL")
    trigger.click()
    selected_csv = False

    def find():
        nonlocal selected_csv
        panel = _panel(page)
        if panel is None and not selected_csv and editor is None:
            csv = _buttons(page, CSV)
            if csv:
                csv.click()
                selected_csv = True
        return panel

    return _wait(page, checkpoint, find, "NO_COLUMN_PANEL"), bool(editor), selected_csv


def _receive(page, checkpoint, received, number, selected_csv):
    clicked = False

    def poll():
        nonlocal clicked, selected_csv
        if len(received) == number:
            return received[-1]
        if len(received) != number - 1:
            raise Stop("UNEXPECTED_DOWNLOAD")
        if not clicked:
            csv = None if selected_csv else _buttons(page, CSV)
            button = _buttons(page, DOWNLOAD)
            if csv and button:
                raise Stop("AMBIGUOUS_CONTROL")
            if len(received) == number - 1:
                if csv:
                    csv.click()
                    selected_csv = True
                elif button:
                    button.click()
                    clicked = True
        return None

    return _wait(page, checkpoint, poll, "DOWNLOAD_TIMEOUT", 60)


def download_export(page, key, directory, received, number, checkpoint, report):
    def before_download():
        checkpoint()
        if len(received) != number - 1:
            raise Stop("UNEXPECTED_DOWNLOAD")

    search = _wait(page, before_download, lambda: _one(controls(page)), "NO_SEARCH")
    search.click()
    count = _wait(page, before_download, lambda: _totals(page), "COUNT_UNKNOWN", 30)
    _wait(page, before_download, lambda: _buttons(page, COLUMN_BUTTON) or _one(controls(page, True)),
          "NO_EXPORT_CONTROL", 25)
    if _totals(page) != count or type(count) is not int or count < 0:
        raise Stop("COUNT_CHANGED")
    report("columns")
    panel, separate, selected_csv = _open_columns(page, before_download)
    evidence = configure_export_columns(panel, key, before_download)
    report("columns_verified", **evidence)
    confirm = panel.get_by_role("button", name=re.compile(
        r"^(?:ok|toepassen|bevestigen|opslaan|download(?:en)?(?: csv)?|exporteren)$", re.I)).filter(visible=True)
    if confirm.count() != 1:
        raise Stop("UNKNOWN_CONFIRMATION")
    report("download")
    before_download()
    confirm.click()
    if separate:
        panel.wait_for(state="hidden")
        button = _wait(page, before_download, lambda: _one(controls(page, True)), "NO_EXPORT_CONTROL")
        button.click()
    item = _receive(page, checkpoint, received, number, selected_csv)
    # Chromium completes its temporary .crdownload before exposing the final
    # GUID file. Poll for that file before Playwright's blocking path() call.

    def finished():
        files = list(directory.iterdir())
        if len(received) != number or len(files) > 1:
            raise Stop("UNEXPECTED_DOWNLOAD")
        if files and files[0].is_file() and not files[0].is_symlink() and not files[0].suffix:
            return files[0]
        return None

    expected = _wait(page, checkpoint, finished, "INCOMPLETE_DOWNLOAD", 60)
    if item.failure() or item.path().resolve() != expected.resolve():
        raise Stop("DOWNLOAD_FAILED")
    completed = datetime.now(TZ)
    pattern = (r"export-\d{4}-\d{2}-\d{2}\.csv" if key == "leden" else
               re.escape(EXPORT_FILENAMES[key][:-4]) + r" ([\d.]+) (?:persoon|personen) gevonden\.csv")
    match = re.fullmatch(pattern, item.suggested_filename, re.I)
    if not match:
        raise Stop("UNEXPECTED_FILENAME")
    data = expected.read_bytes()
    item.delete()
    if len(received) != number:
        raise Stop("UNEXPECTED_DOWNLOAD")
    filename_count = int(match[1].replace(".", "")) if match.groups() else None
    return Download(count, data, completed, filename_count)
