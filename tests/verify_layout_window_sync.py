"""Layout copies in many windows (owner 2026-12-19: Input Display sets saved in the Composer pop-out vanished).
The main window kept the layout it loaded at start; a Dock 👁 press made it save that old copy over the file.
Now every window takes the newest layout when another window saves, and Dock layout actions reload the file first.
usage: python tests/verify_layout_window_sync.py"""
import sys, os, json, threading, tempfile, urllib.request
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]); sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'; os.environ['BP3_DEV_SERVE_SRC'] = '1'
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
results, errors = [], []
def check(name, ok, info=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info != '' else ''), flush=True)
tmp = Path(tempfile.mkdtemp(prefix='bp3-sync-')); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [
    {'id': 'idw', 'type': 'input_display', 'title': 'Input Display', 'x': 100, 'y': 600, 'width': 520, 'height': 340, 'z': 1, 'idLayout': 'pad'},
    {'id': 'clk', 'type': 'clock', 'title': 'Clock', 'x': 10, 'y': 10, 'width': 300, 'height': 100, 'z': 2}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def saved():
    return {w['id']: w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']}
def names(ws): return [x['name'] for x in ws['idw'].get('idSets', [])]
LIVE = "(id=>{const w=ComposerStudio.getActivePage().widgets.find(x=>x.id===id);return w?JSON.parse(JSON.stringify(w)):null})"
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1400, 'height': 900})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    ctx.add_init_script("try{if(!sessionStorage.getItem('t0')){sessionStorage.setItem('t0','1');localStorage.setItem('bp3_master_tts','false');localStorage.setItem('bp3_auto_popout_windows','true')}}catch(e){}")
    main = ctx.new_page(); main.goto(B + '/index.html'); main.wait_for_function("typeof openToolWindow==='function'"); main.wait_for_timeout(4000)
    with main.expect_popup() as info: main.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.set_viewport_size({'width': 1500, 'height': 1000}); c.wait_for_timeout(3000)
    c.evaluate("ComposerStudio.openWidgetSettings('idw')"); c.wait_for_timeout(800)
    c.evaluate("document.querySelector('[data-id-acc-sec=\"sets\"]').click()"); c.wait_for_timeout(300)
    c.locator('#idSetName').fill('จอย'); c.locator('#idSetAdd').click(); c.wait_for_timeout(1000)
    check('Composer pop-out saved set "จอย"', names(saved()) == ['จอย'])
    mw = main.evaluate(LIVE + "('idw')")
    check('main window copy takes the pop-out save at once', [x['name'] for x in (mw.get('idSets') or [])] == ['จอย'], str(mw.get('idSets')))

    # the owner's case: Dock 👁 on another widget
    d = ctx.new_page(); d.goto(B + '/dock.html'); d.wait_for_timeout(3500)
    d.locator('.overlay-widget-item', has_text='Clock').locator('.btn-widget-toggle').click(); d.wait_for_timeout(2500)
    ws = saved()
    check('Dock 👁 hides the clock and the set "จอย" stays', ws['clk'].get('hidden') is True and names(ws) == ['จอย'], f"{ws['clk'].get('hidden')} {names(ws)}")
    check('Composer pop-out copy follows the Dock change (clock hidden)', c.evaluate(LIVE + "('clk')").get('hidden') is True)

    # the pop-out keeps editing after taking the Dock change: its next save must not unhide the clock
    c.locator('#idSetName').fill('คีย์บอร์ด'); c.locator('#idSetAdd').click(); c.wait_for_timeout(1000)
    ws = saved()
    check('the open settings panel still edits the live widget: second set saved, clock still hidden', names(ws) == ['จอย', 'คีย์บอร์ด'] and ws['clk'].get('hidden') is True, f"{names(ws)} {ws['clk'].get('hidden')}")

    # a window that missed the message: change the file behind every window's back, then press a Dock button
    lay = launch_dev.get_layout(); lay = json.loads(json.dumps(lay))
    for w in lay['pages'][0]['widgets']:
        if w['id'] == 'idw': w['idSets'].append({'id': 'sx', 'name': 'ไฟล์', 'cfg': {'idLayout': 'fps'}})
    launch_dev.save_layout(lay)
    check('main window copy is old now (missed change)', len(main.evaluate(LIVE + "('idw')").get('idSets') or []) == 2)
    d.locator('.overlay-widget-item', has_text='Clock').locator('.btn-widget-toggle').click(); d.wait_for_timeout(2500)
    ws = saved()
    check('Dock 👁 reloads the file first: the missed set survives, clock shown again', names(ws) == ['จอย', 'คีย์บอร์ด', 'ไฟล์'] and not ws['clk'].get('hidden'), f"{names(ws)} {ws['clk'].get('hidden')}")
    d.locator('#btnHideAllOverlay').click(); d.wait_for_timeout(2500); ws = saved()
    check('Dock hide-all keeps the sets', names(ws) == ['จอย', 'คีย์บอร์ด', 'ไฟล์'] and ws['idw'].get('hidden') is True)
    d.locator('#btnHideAllOverlay').click(); d.wait_for_timeout(2500); ws = saved()
    check('Dock show-all brings widgets back, sets kept', names(ws) == ['จอย', 'คีย์บอร์ด', 'ไฟล์'] and not ws['idw'].get('hidden') and not ws['clk'].get('hidden'))

    # an older save arriving late is ignored
    c.wait_for_timeout(500)
    c.evaluate("new BroadcastChannel('bp3_system_channel').postMessage({event:'CANVAS_LAYOUT_SAVED',from:'old',payload:{updatedAt:1,activePageId:'p',pages:[{id:'p',name:'p',widgets:[]}]}})")
    main.wait_for_timeout(800)
    check('a late, older layout message changes nothing', main.evaluate("ComposerStudio.getActivePage().widgets.length") == 2)

    # Dock set buttons still work with all this
    d.wait_for_timeout(2500)
    d.locator('.id-set-btn[data-id-set="sx"]').click(); d.wait_for_timeout(2500); ws = saved()
    check('Dock set button still switches the widget', ws['idw'].get('idLayout') == 'fps' and ws['idw'].get('idSetOn') == 'sx')
    check('Composer pop-out shows the switched set', c.evaluate(LIVE + "('idw')").get('idSetOn') == 'sx')
    check('no page errors', not errors, '; '.join(errors[:3]))
    b.close()
srv.shutdown()
print('ALL PASS' if all(results) else 'SOME FAILED'); os._exit(0 if all(results) else 1)
