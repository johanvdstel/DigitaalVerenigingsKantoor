from pathlib import Path
from runpy import run_path
import os,sys
from time import monotonic
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parent))
import leden_auto as b
from playwright.sync_api import sync_playwright,TimeoutError as PWTimeout

b.REPORT=b.ROOT/'technische-resultaten'/'a3.txt'
retry=b.REPORT.with_name('opnieuw')
source=Path(__file__).with_name('reeks.py')

def run():
    start=monotonic()
    retry.unlink(missing_ok=True)
    b.REPORT.write_text('',encoding='utf-8')
    with TemporaryDirectory(prefix='DVK-A3-') as tmp, sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=False,downloads_path=tmp,chromium_sandbox=True)
        ctx=browser.new_context(accept_downloads=True)
        try:
            b.note('Chrome '+browser.version+' — meld je aan bij CKC en laat Mijn overzicht open')
            page=ctx.new_page()
            page.goto('https://club.sportlink.com/',wait_until='domcontentloaded')
            deadline=monotonic()+300
            while monotonic()<deadline and ctx.pages:
                tabs=[p for p in ctx.pages if b.club(p) and urlsplit(p.url).path.rstrip('/')=='/dashboard']
                if len(tabs)==1:
                    page=tabs[0]
                    page.set_default_timeout(12000)
                    page.get_by_text('Mijn taken',exact=True).filter(visible=True).first.wait_for(timeout=30000)
                    break
                try:ctx.pages[0].wait_for_url('https://clubweb.sportlink.com/dashboard**',timeout=1000,wait_until='commit')
                except PWTimeout:pass
            else:raise b.Stop('Geen uniek dashboard')
            b.note(f'Dashboard na {monotonic()-start:.1f} s')
            action='attempt'
            nr=0
            while browser.is_connected() and not page.is_closed():
                nr+=1
                b.note(f'Poging {nr} — {action}')
                try:
                    code=run_path(str(source))
                    code[action](page)
                    break
                except Exception as exc:
                    if b.phase=='Afmelden':action='logout'
                    reason=str(exc) if isinstance(exc,b.Stop) else type(exc).__name__
                    b.note(f'GESTOPT bij {b.phase} — {reason}')
                    try: code['diagnostics'](page)
                    except Exception:pass
                    b.note('Testpauze. Laat Chrome open voor correctie. Ctrl+C sluit de sessie.')
                    while not retry.exists():
                        if page.is_closed() or not browser.is_connected():return
                        try:page.wait_for_event('close',timeout=1000)
                        except PWTimeout:pass
                    retry.unlink()
        finally:
            ctx.close()
            browser.close()
            b.note(f'Chrome gesloten na {monotonic()-start:.1f} s inclusief aanmelding en eventuele testpauzes')

if __name__=='__main__':
    os.umask(0o077)
    try:run()
    except KeyboardInterrupt:print('Gestopt')
    except Exception as exc:b.note('Afgebroken: '+type(exc).__name__)
