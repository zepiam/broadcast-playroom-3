"""Connection budget (v3.152 fix): the browser keeps at most 6 connections open to the app, and every request waits for a
free one. In v3.151 each app window held two that never close (the presence stream and the Input Display key stream,
even for a hidden Composer canvas), so with the main window, the Composer and one tool window open the alert page list
never arrived and the "add alert" button did nothing.
Checks, with an Input Display and two alert pages on the layout:
- main window + Composer + 5 tool windows hold at most 3 never-ending connections
- requests still answer at once, and the real "add alert" button asks which alert page
- the OBS page is shown while the main window is open
Run: BP3_TEST_ISOLATE=1 python tests/verify_connection_budget.py"""
import sys, os, threading, tempfile, json, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ.setdefault('BP3_TEST_ISOLATE', '1')
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright

tmp = tempfile.mkdtemp()
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(tmp) / 'user_roster.json': [_p]   # never touch the real viewer list
launch_dev._save_user_roster = lambda data: None
launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': [
    {'id': 'id1', 'type': 'input_display', 'x': 100, 'y': 700, 'width': 600, 'height': 300},
    {'id': 'c1', 'type': 'clock', 'x': 1500, 'y': 40, 'width': 300, 'height': 100}]}]})
INFL, lk = {}, threading.Lock()
class H(launch_dev.QuietHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        k = self.path.split('?')[0]
        with lk: INFL[k] = INFL.get(k, 0) + 1
        try: super().do_GET()
        finally:
            with lk: INFL[k] -= 1
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def api(path, body=None):
    req = urllib.request.Request(B + path, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=10).read())
cfg = api('/api/event-alerts/config'); cfg['extraPages'] = [{'id': 'p2', 'name': 'ช่วงพัก', 'alerts': json.loads(json.dumps(cfg['alerts']))}]; api('/api/event-alerts/config', cfg)
res, errs = [], []
def rec(n, ok, d=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d != '' else ''), flush=True)
LONG = ('/api/app-presence/stream', '/api/input/stream')
def held(): return sum(v for k, v in INFL.items() if k in LONG and v > 0)
FETCH = """(async () => { const c = new AbortController(); const t = setTimeout(() => c.abort(), 5000); const t0 = performance.now();
  try { await fetch('/api/event-alerts/config', { cache: 'no-store', signal: c.signal }); return Math.round(performance.now() - t0); } catch (e) { return -1; } finally { clearTimeout(t); } })()"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1600, 'height': 950})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errs.append(str(e)[:200])))
    m = ctx.new_page(); m.goto(B + '/index.html'); m.wait_for_timeout(3000)
    with m.expect_popup() as info: m.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_timeout(4000)
    for name in ['alerts', 'chat', 'tts', 'settings', 'viewer']:
        with m.expect_popup() as i2: m.evaluate("(n) => openToolWindow(n)", name)
        i2.value.wait_for_timeout(2500)
    cp.bring_to_front(); cp.wait_for_timeout(3500)
    live = {k: v for k, v in INFL.items() if k in LONG and v > 0}
    rec('main + Composer + 5 tool windows hold at most 3 never-ending connections (was 2 per window)', held() <= 3, live)
    rec('one presence stream: tool windows opened from the main window leave presence to it', INFL.get('/api/app-presence/stream', 0) == 1, live)
    ms = cp.evaluate(FETCH)
    rec('a request from the Composer still answers at once', 0 <= ms < 2000, f'{ms} ms')
    cp.locator('.btn-add-widget[data-widget-type="event_alert"]').first.click()
    t0 = time.time(); got = []
    while time.time() - t0 < 6 and not got:
        got = cp.locator('#composerAlertPagePick [data-pick-alert-page]').all_text_contents(); cp.wait_for_timeout(100)
    rec('the real "add alert" button asks which alert page', got == ['หน้า 1', 'ช่วงพัก'], f'{got} after {time.time() - t0:.1f} s')
    cp.locator('#composerAlertPagePick [data-pick-alert-page="p2"]').click(); cp.wait_for_timeout(800)
    ws = [w for w in cp.evaluate("ComposerStudio.getActivePage().widgets") if w['type'] == 'event_alert']
    rec('picking a page adds the alert widget on that page', len(ws) == 1 and ws[0].get('alertPage') == 'p2', ws and ws[0].get('alertPage'))
    ob = ctx.new_page(); ob.goto(B + '/overlay.html'); ob.wait_for_timeout(3000)
    rec('the OBS page is shown while the main window is open', not ob.evaluate("document.documentElement.classList.contains('bp3-app-offline')") and api('/api/app-presence').get('active') is True)
    rec('no page errors', not errs, errs[:3])
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'FAILED', flush=True)
sys.exit(0 if all(res) else 1)
