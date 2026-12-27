"""A3.2b — one members export, no DVK publication."""
import os
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 'w2/code/Prototype'))
from dvk.duty_control_presenter import validate_export_bytes

REPORT = ROOT / 'technische-resultaten' / 'a32b.txt'
HOST = 'clubweb.sportlink.com'
phase = 'Voorbereiding'
current = None

class Stop(Exception):
    pass

def note(message):
    global phase
    phase = message
    print(message, flush=True)
    with REPORT.open('a', encoding='utf-8') as f:
        print(message, file=f)

def club(tab):
    url = urlsplit(tab.url)
    return url.scheme == 'https' and url.netloc == HOST

def check(page):
    if not club(page) or page.locator('input[type=password]:visible').count():
        raise Stop('Clubweb verlaten of opnieuw aanmelden vereist')

def wait_one(page, find, seconds=15):
    end = monotonic() + seconds
    while True:
        check(page)
        options = find()
        if len(options) == 1:
            return options[0]
        if monotonic() >= end:
            raise Stop(f'Geen eenduidige keuze ({len(options)} bereikbaar)')
        page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => resolve(true)))')

def reachable(locator):
    indices = locator.evaluate_all("""nodes => nodes.flatMap((node,i) => {
        const r = node.getBoundingClientRect();
        const top = document.elementFromPoint(r.left+r.width/2, r.top+r.height/2);
        return top && node.contains(top) ? [i] : [];
    })""")
    return [locator.nth(i) for i in indices]

def menu(page):
    named = reachable(page.get_by_role('button',name=re.compile('menu|navigatie',re.I)))
    if len(named)==1:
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
    result=menu(page)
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
        raise Stop('Menuknop naast Mijn overzicht niet eenduidig herkend')
    (result[0] if isinstance(result,list) else result).click()

def controls(page, export=False):
    found=[]
    for frame in page.frames:
        if not club(frame): continue
        if export:
            label=re.compile(r'\b(?:export(?:eren)?|csv|download(?:en)?)\b',re.I)
            candidates=frame.get_by_role('button',name=label).or_(frame.get_by_role('link',name=label)).or_(
                frame.locator('[title*="export" i], [aria-label*="export" i], [title*="csv" i]'))
        else:
            pattern=re.compile(r'^(?:zoek(?:en)?|personen zoeken|zoek personen|lid zoeken|leden zoeken|search)(?:\s*\(.*\))?$',re.I)
            candidates=frame.get_by_role('button',name=pattern).or_(
                frame.locator('button,[role=button],input[type=submit],[title],[aria-label]').filter(has_text=pattern)
            ).or_(frame.locator('[title="Zoeken" i],[aria-label="Zoeken" i],[title="Zoek" i],[aria-label="Zoek" i]'))
        found.extend(reachable(candidates.filter(visible=True)))
    return found

# Only return numerical totals. No page text or member details leave the browser.
COUNT = r"""() => {
    const totals=new Set();
    for(const line of document.body.innerText.split(/\n/)){
        const text=line.trim().replace(/\s+/g,' ');
        const m=text.match(/\b([\d.]+)\s+(?:personen|leden|resultaten|records)\b/i)
          || text.match(/^(?:personen|leden|resultaten|zoekresultaten|aantal personen|totaal)\s*[:(]?\s*(\d[\d.]*)\)?$/i)
          || text.match(/\b\d+\s*[-–]\s*\d+\s+van\s+(\d[\d.]*)\b/i);
        if(m && /^\d+(?:\.\d{3})*$/.test(m[1])) totals.add(Number(m[1].replaceAll('.','')));
    }
    return [...totals].filter(n=>n>0);
}"""

def totals(page):
    return sorted({n for f in page.frames if club(f) for n in f.evaluate(COUNT)})

def run_export(page):
    note('Hoofdmenu openen')
    def labels(name):
        return reachable(page.get_by_text(name,exact=True).filter(visible=True))
    check(page)
    if not labels('Personen'):
        open_menu(page)
    for name in ['Personen','Zoeken','Algemeen']:
        note('Navigatie naar '+name)
        wait_one(page,lambda:labels(name)).click()
    note('Leden zoeken')
    wait_one(page,lambda:controls(page)).click()
    note('Schermtelling uitlezen')
    count=wait_one(page,lambda:totals(page),30)
    note(f'Schermtelling {count} — exportknop zoeken')
    button=wait_one(page,lambda:controls(page,True),25)
    if totals(page)!=[count]:
        raise Stop('Schermtelling veranderde vóór export')
    note('Exportknop gevonden — klik uitvoeren')
    downloads = []
    receive = downloads.append
    page.on('download', receive)
    try:
        try:
            button.click()
        except PWTimeout:
            raise Stop('Exportknop niet tijdig aanklikbaar') from None
        note('Exportklik voltooid — wachten op Download, CSV-keuze of bestand')
        deadline = monotonic() + 60
        selected = False
        download_clicked = False
        while not downloads:
            check(page)
            if monotonic() >= deadline:
                dialogs = page.get_by_role('dialog').count()
                items = page.get_by_role('menuitem').count()
                raise Stop(f'Geen download ontvangen; zichtbare dialogen {dialogs}, menuopties {items}')
            if not download_clicked:
                targets = []
                label = re.compile(r'^download(?:en)?(?: (?:csv|bestand))?$', re.I)
                for frame in page.frames:
                    if not club(frame): continue
                    controls_by_name = frame.get_by_role('button', name=label).or_(
                        frame.get_by_role('link', name=label)).or_(
                        frame.get_by_role('menuitem', name=label))
                    found = reachable(controls_by_name.filter(visible=True))
                    if not found:
                        found = reachable(frame.get_by_text(label).filter(visible=True))
                    targets.extend(found)
                if downloads: break
                if len(targets) > 1:
                    raise Stop('Meerdere Download-knoppen, geen keuze gemaakt')
                if targets:
                    note('Download-knop gevonden — klik uitvoeren')
                    targets[0].click(timeout=15000)
                    download_clicked = True
                    note('Download aangeklikt — wachten op bestand')
                    continue
            if not selected and not download_clicked:
                options = []
                csv_label = re.compile(r'\bcsv\b',re.I)
                for frame in page.frames:
                    if not club(frame): continue
                    csv = frame.get_by_role('menuitem', name=csv_label)
                    for role in ('button', 'link'):
                        csv = csv.or_(frame.get_by_role('dialog').get_by_role(role, name=csv_label))
                        csv = csv.or_(frame.get_by_role('menu').get_by_role(role, name=csv_label))
                    options.extend(reachable(csv.filter(visible=True)))
                if downloads: break
                if len(options)>1:
                    raise Stop('Meerdere CSV-keuzes, geen optie aangeklikt')
                if options:
                    note('CSV-menuoptie aanklikken')
                    options[0].click()
                    selected = True
                    note('CSV gekozen — wachten op download')
                    continue
            if not downloads:
                try:
                    page.wait_for_event('download', timeout=300)
                except PWTimeout:
                    pass
        if len(downloads)!=1:
            raise Stop('Meerdere downloads ontvangen')
        download=downloads[0]
    finally:
        page.remove_listener('download', receive)
    note('Download voltooien')
    if download.failure(): raise Stop('Chrome meldt mislukte download')
    name=download.suggested_filename
    if not re.fullmatch(r'export-[0-9]{4}-[0-9]{2}-[0-9]{2}\.csv',name,re.I):
        raise Stop('Onverwachte Sportlink-bestandsnaam')
    src=download.path()
    data=src.read_bytes()
    note('DVK-validatie')
    try:
        _,rows=validate_export_bytes(data,'leden','Leden')
    except ValueError:
        raise Stop('DVK weigert CSV-structuur, tekencodering of kolomkoppen') from None
    ids=[r['Rel. code'].strip() for r in rows]
    note(f'CSV-regels {len(rows)}, unieke gevulde codes {len(set(ids)-{""})}, lege codes {ids.count("")}')
    if not rows or len(rows)!=count or len(set(ids))!=count or '' in ids:
        raise Stop('Telling of relatiecodes niet in orde')
    extra=['Afmelddatum','Postcode','Huisnummer','Toevoeging','Straatnaam','Plaats','Achternaam','Voorletter(s)','Tussenvoegsel(s)','Roepnaam']
    missing=[k for k in extra if k not in rows[0]]
    if missing: raise Stop('Ontbrekende kolommen: '+', '.join(missing))
    dest=Path.home()/'Downloads'/name
    note('Gevalideerde download bewaren')
    # Publish complete bytes atomically without replacing any pre-existing name.
    with TemporaryDirectory(dir=dest.parent,prefix='.dvk-a32b-') as stage:
        temp=Path(stage)/name
        with temp.open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if temp.read_bytes()!=data: raise Stop('Kopie wijkt af van download')
        try: os.link(temp,dest)
        except FileExistsError: raise Stop(f'Bestand bestaat al, niets overschreven: {dest}') from None
    note(f'Opgeslagen: {dest}')
    if dest.read_bytes()!=data: raise Stop('Eindcontrole bytes mislukt')
    note('GESLAAGD — 16 kolommen aanwezig, telling klopt, originele bytes bevestigd.')

def run():
    global current
    if not (Path.home()/'Downloads').is_dir(): raise Stop('Persoonlijke Downloads-map ontbreekt')
    with TemporaryDirectory(prefix='DVK-A32b-') as tmp, sync_playwright() as pw:
        note('Chrome starten')
        browser=pw.chromium.launch(channel='chrome',headless=False,downloads_path=tmp,chromium_sandbox=True)
        ctx=browser.new_context(accept_downloads=True)
        try:
            page=ctx.new_page()
            page.set_default_timeout(12000)
            note('Meld je aan bij CKC en laat Mijn overzicht open. De proef gaat zelf verder.')
            page.goto('https://club.sportlink.com/',wait_until='domcontentloaded')
            deadline=monotonic()+300
            while monotonic()<deadline:
                dashboards=[p for p in ctx.pages if club(p) and urlsplit(p.url).path.rstrip('/')=='/dashboard']
                if len(dashboards)==1:
                    current=dashboards[0]
                    current.get_by_text('Mijn overzicht',exact=True).filter(visible=True).first.wait_for(timeout=30000)
                    current.get_by_text('Mijn taken',exact=True).filter(visible=True).first.wait_for(timeout=30000)
                    run_export(current)
                    return
                if not ctx.pages: raise Stop('Chrome is gesloten')
                try:
                    ctx.pages[0].wait_for_url('https://clubweb.sportlink.com/dashboard**',timeout=1000,wait_until='commit')
                except PWTimeout: pass
            raise Stop('Geen uniek dashboard binnen vijf minuten')
        finally:
            ctx.close()
            browser.close()

if __name__=='__main__':
    os.umask(0o077)
    REPORT.write_text('',encoding='utf-8')
    try: run()
    except (Exception,KeyboardInterrupt) as exc:
        reason=str(exc) if isinstance(exc,Stop) else type(exc).__name__
        if isinstance(exc,OSError): reason+=f' (systeemfout {exc.errno})'
        note(f'GESTOPT bij {phase} — {reason}')
        sys.exit(1)
