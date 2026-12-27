"""One independent A3 attempt. No production writes."""
import csv, re, os, sys
from pathlib import Path
from time import monotonic
from tempfile import TemporaryDirectory
from datetime import datetime, date
from zoneinfo import ZoneInfo
from collections import Counter
import leden_auto as base
from dvk.sportlink_exports import EXPORT_FILENAMES
from dvk.duty_control_presenter import validate_export_bytes
from dvk.no_show import season_id
from dvk.export_set import possible_assignments
from playwright.sync_api import TimeoutError as PWTimeout

note, Stop, check, club, wait_one, reachable = base.note,base.Stop,base.check,base.club,base.wait_one,base.reachable
controls = base.controls
def totals(page):
    return sorted({n for f in page.frames if club(f) for n in f.evaluate(r"""()=>
        Array.from(document.body.innerText.matchAll(/\b(\d[\d.]*)\s+personen\s+gevonden\b/gi),
                   m=>Number(m[1].replaceAll('.','')))""") if n>0})
groups={
 'leden':[],
 'functies':['Functie','Coach'],
 'commissies':['Commissies (vereniging)','Commissiefuncties (vereniging)'],
 'teams':['Bondsteam','Lokaal team','Rol binnen team'],
 'vrijwilligers_periode':[]}
extra={
 'leden':['Afmelddatum','Postcode','Huisnummer','Toevoeging','Straatnaam','Plaats','Achternaam','Voorletter(s)','Tussenvoegsel(s)','Roepnaam'],
 'functies':['Naam'],'commissies':['Naam','Begindatum','Einddatum'],
 'teams':['Naam','Teamsoort','Speeldag'],'vrijwilligers_periode':['Volledige naam']}
def home(p):
    check(p)
    p.goto('https://clubweb.sportlink.com/dashboard',wait_until='domcontentloaded')
    p.get_by_text('Mijn taken',exact=True).filter(visible=True).first.wait_for()
    check(p)

def nav(p,k):
    note('Hoofdmenu '+k)
    base.open_menu(p)
    for name in ['Vrijwilligers' if k=='vrijwilligers_periode' else 'Personen','Zoeken',
                 'Algemeen' if k=='leden' else EXPORT_FILENAMES[k][:-4]]:
        note('Navigatie '+name)
        if name in ('Commissies','Teams','Functies','Algemeen'):
            p.locator('button').filter(has_text=re.compile('^'+name+'$')).filter(visible=True).click()
        else:
            p.get_by_text(name,exact=True).filter(visible=True).click()

def diagnostics(p):
    # No field values, names, IDs, inner text or option labels in reports.
    if not club(p): return
    info=p.evaluate("""() => {
      const out={};
      for(const el of document.querySelectorAll('input,select,button,[role],label,textarea,*')) {
        const tag=el.tagName.toLowerCase();
        if(!/^(input|select|button|textarea|label|mat-select|mat-checkbox|ng-select|p-multiselect|ion-select|ion-checkbox|option|li|svg)$/.test(tag)) continue;
        const key=tag+(tag==='input'?':'+el.type:'')+(el.getClientRects().length?'':'-hidden');
        out[key]=(out[key]||0)+1;
      }
      return out;
    }""")
    note('Schermstructuur '+str(info))
    for label in sum(groups.values(),[])+['Periode','Datum vanaf','Datum t/m','Alles selecteren','Selecteer alles','Alle']:
        loc=p.get_by_text(re.compile('^'+re.escape(label)+r'\s*:?$',re.I)).filter(visible=True)
        if loc.count():
            note(label+' '+str(loc.first.evaluate("""e=>Array.from({length:5},()=>{if(!e)return null;const t=[e.tagName.slice(0,30),e.childElementCount,e.querySelectorAll('input,select,button,[role=combobox]').length]; e=e.parentElement;return t})""")))

def field(p,label):
    pattern=re.compile('^'+re.escape(label)+r'\s*[:*]?$',re.I)
    loc=p.get_by_label(pattern).filter(visible=True)
    if loc.count()==1:return loc
    node=p.get_by_text(pattern).filter(visible=True)
    node.first.wait_for(timeout=6000)
    if node.count()!=1: raise Stop('Veld niet uniek: '+label)
    for _ in range(4):
        node=node.locator('..')
        sel=node.locator('select,ng-select,mat-select,p-multiselect,ion-select,[role=combobox],input:not([type=hidden]),button').filter(visible=True)
        if sel.count()==1:return sel
        if sel.count()>1:
            outer=sel.locator('xpath=..')
            break
    raise Stop('Keuzelijst niet herkenbaar: '+label)

def select_all(p,label):
    note('Selectie '+label)
    field_label=p.locator('label').filter(has_text=re.compile('^'+re.escape(label)+r'\s*:?$',re.I)).filter(visible=True)
    field_label.first.wait_for(timeout=5000)
    widget=field_label.locator('../..')
    if widget.count()!=1 or widget.locator('.ICON-DROPDOWN').count()!=1:
        raise Stop('Onbekend selectietype')
    trigger=widget.locator(':scope > div').nth(1)
    trigger.click()
    panel=widget.locator('../..')
    all_button=panel.get_by_text('Selecteer alles',exact=True)
    options=panel.locator('li input[type=checkbox]')
    options.first.wait_for(state='attached',timeout=8000)
    n=options.count()
    if not options.evaluate_all('ns=>ns.every(n=>n.checked)'):
        all_button.click()
    p.wait_for_function("() => Array.from(document.querySelectorAll('li input[type=checkbox]')).every(n=>n.checked)",timeout=4000)
    if not n or n!=options.count() or not options.evaluate_all('ns=>ns.every(n=>n.checked)'):
        raise Stop('Niet alle keuzes bevestigd')
    note(f'{label}: {n} van {n} geselecteerd')
    panel.locator("button:has(.ICON-CHECK)").click()
    options.first.wait_for(state='hidden',timeout=4000)

def season(p):
    note('Seizoencontrole')
    y=int(season_id(datetime.now(ZoneInfo('Europe/Amsterdam')).date())[:4])
    values=[]
    for label in ['Periode','Datum vanaf','Datum t/m']:
        v=field(p,label).evaluate("e=>e.tagName==='SELECT'?e.selectedOptions[0]?.text:(e.value||e.innerText)")
        values.append((v or '').strip())
    if values[0]!=f'01-07-{y} 30-06-{y+1}':raise Stop('Periode niet bevestigd')
    for s,expected in zip(values[1:],[date(y,7,1),date(y+1,6,30)]):
        short=f"{expected.day} {'jul' if expected.month==7 else 'jun'} {expected.year}"
        if s.lower()!=short and not any(s==expected.strftime(fmt) for fmt in ['%d-%m-%Y','%d/%m/%Y','%Y-%m-%d']):raise Stop('Seizoendatum niet bevestigd')
    note(f'Seizoen {y}/{y+1}, 01-07-{y} t/m 30-06-{y+1}')

def download_csv(page):
    note('Zoeken')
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
    src=download.path()
    data=src.read_bytes()
    download.delete()
    return count,name,data

def verify(k,count,name,data):
    target=EXPORT_FILENAMES[k]
    pattern=r'export-\d{4}-\d{2}-\d{2}\.csv' if k=='leden' else re.escape(target[:-4])+r' ([\d.]+) personen gevonden\.csv'
    match=re.fullmatch(pattern,name,re.I)
    if not match:raise Stop('Onverwachte oorspronkelijke exportnaam')
    try:
        text,rows=validate_export_bytes(data,k,k)
    except ValueError:raise Stop('DVK weigert CSV-structuur of codering') from None
    if not rows:raise Stop('Lege export')
    missing=set(extra[k])-rows[0].keys()
    if missing:raise Stop('Kolommen ontbreken: '+', '.join(sorted(missing)))
    key='Relatiecode' if k=='vrijwilligers_periode' else 'Rel. code'
    codes=Counter(r[key].strip() for r in rows)
    empty=codes.pop('',0)
    n=len(rows)
    unique=len(codes)
    note(f'{k}: scherm {count}, records {n}, uniek {unique}, lege codes {empty}, codes met meerdere regels {sum(v>1 for v in codes.values())}')
    if empty or (not groups[k] and unique!=n):raise Stop('Onvolledige of dubbele sleutel')
    if count not in {unique,n}:raise Stop('Onverklaarde telling')
    if match.groups() and int(match.group(1).replace('.','')) not in {unique,n}:raise Stop('Afwijkende telling in bestandsnaam')
    try: sep=csv.Sniffer().sniff(text[:8192],delimiters=';,\t').delimiter
    except csv.Error:sep=';'
    note(f'{name} → {target}; UTF-8, BOM={data.startswith(bytes.fromhex("efbbbf"))}, scheiding {sep!r}, kolommen {len(rows[0])}, DVK geldig')
    return set(codes)

def attempt(p):
    start=monotonic()
    files={}
    codes={}
    for k in groups:
        t=monotonic()
        home(p)
        nav(p,k)
        for label in groups[k]:select_all(p,label)
        if k=='vrijwilligers_periode':season(p)
        count,name,data=download_csv(p)
        codes[k]=verify(k,count,name,data)
        files[k]=(name,data)
        note(f'{k} gereed in {monotonic()-t:.1f} s')
    note('Integrale controle')
    options,_=possible_assignments(tuple(files.values()))
    if tuple(files) not in options or len(files)!=5:raise Stop('Set niet correct toe te wijzen')
    for k in list(groups)[1:]:
        note(f'{k}: {len(codes[k]-codes["leden"])} onbekende codes, {len(codes["leden"]-codes[k])} leden zonder regel')
    root=Path.home()/'Downloads'
    if not root.is_dir():raise Stop('Downloads ontbreekt')
    with TemporaryDirectory(dir=root,prefix='.a3-') as tmp:
        stage=Path(tmp)/'set'
        stage.mkdir(mode=0o700)
        for name,data in files.values():
            with (stage/name).open('xb') as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if (stage/name).read_bytes()!=data:raise Stop('Afwijkende bytes')
        from uuid import uuid4
        dest=root/('DVK-A3-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid4().hex[:8])
        if os.path.lexists(dest):raise Stop('Doel bestaat al')
        stage.rename(dest)
    for name,data in files.values():
        if (dest/name).read_bytes()!=data:raise Stop('Eindcontrole mislukt')
        note('Bestand '+str(dest/name))
    note(f'VIJF EXPORTS GEREED in {monotonic()-start:.1f} s')
    logout(p)

def logout(p):
    note('Afmelden')
    home(p)
    base.open_menu(p)
    wait_one(p,lambda:reachable(p.get_by_text('Uitloggen',exact=True))).click()
    p.wait_for_url(re.compile(r'^https://(?:idm|club)\.sportlink\.com/'),timeout=20000,wait_until='commit')
    note('Clubweb verlaten na Uitloggen')
