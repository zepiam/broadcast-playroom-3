"""men9ch.com (the owner's own site) -> donation alerts and the Goal bar, against a fake men9ch on this PC.
Hidden on PCs without men9ch.enable; the secret is checked, stored protected and never shown; old donations never
alert; TrueMoney waits for the donor's name; a slip transfer alerts at once and shows grey on the bar until it is
approved (no second alert) or rejected; the bar = the site's latest total + EasyDonate/Hiwdo since the goal started,
with the site's target; men9ch money never enters BP3's own totals; no goal on the site -> a warning and a refresh."""
import sys, os, threading, tempfile, time, json, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True
ROOT, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, ROOT); os.chdir(ROOT)
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import urllib.parse as _up

# ── the fake men9ch site ──
SITE = {'goal': {'id': 'g1', 'title': 'ไมค์ใหม่', 'target': 5000, 'raised': 1600}, 'pending': 0, 'log': [], 'calls': [], 'bad': 0}
LOCK = threading.Lock()
def site_add(**it):
    with LOCK:
        SITE['log'].append(dict(it))
class FakeM9(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = _up.urlparse(self.path); q = _up.parse_qs(u.query)
        if u.path != '/api/bp3/donations':
            self.send_response(404); self.end_headers(); return
        if SITE.get('down'):
            SITE['calls'].append('down'); self.send_response(SITE['down']); self.end_headers(); return
        if self.headers.get('Authorization') != 'Bearer good-secret-123':
            SITE['bad'] += 1; SITE['calls'].append('401'); self.send_response(401); self.end_headers(); return
        with LOCK:
            if 'since' in q and not q['since'][0].isdigit():
                SITE['calls'].append('badcur'); self.send_response(400); self.end_headers(); return
            since = int(q['since'][0]) if 'since' in q else None
            SITE['calls'].append(since)
            size = SITE.get('page', 50)
            items = [] if since is None else SITE['log'][since:since + size]
            body = {'ok': True, 'server_time': '2026-12-16T00:00:00Z', 'cursor': str(len(SITE['log']) if since is None else since + len(items)),
                    'goal': dict(SITE['goal'], currency='THB', started_at='2026-12-01T00:00:00Z', ended_at=None) if SITE['goal'] else None,
                    'pending_total': SITE['pending'], 'items': items, 'more': since is not None and since + len(items) < len(SITE['log'])}
            if SITE.get('server_time'): body['server_time'] = SITE['server_time']
        b = json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
_fs = ThreadingHTTPServer(('127.0.0.1', 0), FakeM9); threading.Thread(target=_fs.serve_forever, daemon=True).start()
os.environ['BP3_MEN9CH_URL'] = 'http://127.0.0.1:%d' % _fs.server_port

import launch_dev
from chat_bridge import chat_bridge
from men9ch_alerts import Men9chAlerts
from playwright.sync_api import sync_playwright
ThreadingHTTPServer.request_queue_size = 128
chat_bridge.translate_mode = 'off'
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
tmp = tempfile.mkdtemp()
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(launch_dev.LAYOUT_FILE).parent / 'user_roster.json': [_p]   # never touch the real viewer list
launch_dev._save_user_roster = lambda data: None
OE = launch_dev.overlay_events
OE._goal = None
PUB = []
def publish(item):
    PUB.append(item); return OE.publish(item)
M = Men9chAlerts(Path(tmp) / 'men9ch_alerts.dat', publish, protect=lambda b: b[::-1], unprotect=lambda b: b[::-1], interval=1, name_wait=3)
launch_dev.men9ch_alerts = M
alerts_of = lambda: [p['payload'] for p in PUB if p['event'] == 'EVENT_ALERT']

# ── hidden on every other PC ──
rec('without men9ch.enable: hidden, nothing in the goal numbers, connect refused',
    M.public() == {'enabled': False, 'connected': False, 'state': 'disabled'} and M.goal_numbers() == {} and not M.enabled())
try: M.connect('good-secret-123'); refused = False
except ValueError: refused = True
rec('connect is refused while hidden', refused and not SITE['calls'])
M.unlock.write_text('', encoding='utf-8')
rec('with men9ch.enable: offered, asks to connect first', M.public()['enabled'] and M.goal_numbers() == {'men9ch_on': 1})

srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_port}'
def api(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    try: return json.loads(urllib.request.urlopen(req).read())
    except urllib.error.HTTPError as e: return json.loads(e.read() or b'{}')
launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': [
    {'id': 'ea1', 'type': 'event_alert', 'title': 'แจ้งเตือนอีเวนต์', 'x': 0, 'y': 0, 'width': 1920, 'height': 900},
    {'id': 'gm', 'type': 'goal_bar', 'x': 0, 'y': 920, 'width': 900, 'height': 110, 'goalKind': 'donate', 'goalSrc': {'men9ch': True}, 'goalBase': {}},
    {'id': 'gn', 'type': 'goal_bar', 'x': 960, 'y': 920, 'width': 900, 'height': 110, 'goalKind': 'donate', 'goalTarget': 1000, 'goalBase': {}}]}]})
cfg = api('/api/event-alerts/config')
for k, a in cfg['alerts'].items(): a['duration'] = 2
cfg['global']['gap'] = 0
api('/api/event-alerts/config', cfg)
site_add(id='p_old', status='approved', name='คนเก่า', amount=50, message='', channel='truemoney', method='voucher', completed_at='x')   # before connecting

# ── connecting ──
bad = api('/api/men9ch/connect', {'secret': 'wrong'})
rec('wrong secret -> error, nothing stored', 'error' in bad and not M.path.exists() and not M.public()['connected'])
st = api('/api/men9ch/connect', {'secret': 'good-secret-123'})
rec('right secret -> connected, the site goal read', st.get('connected') and st['goal']['target'] == 5000 and st['goal']['raised'] == 1600 and st['account'] == 'ไมค์ใหม่')
rec('status never returns the secret', 'good-secret-123' not in json.dumps(api('/api/men9ch/status')))
rec('secret stored protected on disk (not plain)', M.path.exists() and b'good-secret-123' not in M.path.read_bytes())
rec('first call asks without a cursor: donations already on the site never alert', [c for c in SITE['calls'] if c != '401'][0] is None and not alerts_of())
gc = api('/api/goal-counts')
rec('goal numbers for the Goal bar: site total, target, waiting slips', gc.get('men9ch_on') == 1 and gc.get('men9ch_goal') == 1 and gc.get('men9ch_raised') == 1600 and gc.get('men9ch_target') == 5000 and gc.get('men9ch_pending') == 0)

COLLECT = """() => { window.__alerts = []; const seen = new WeakSet(); if (window.__eaObs) window.__eaObs.disconnect();
  (window.__eaObs = new MutationObserver(() => { document.querySelectorAll('.bp3ea-box').forEach(b => { if (seen.has(b)) return; seen.add(b); const c = b.querySelector('.bp3ea-card');
    window.__alerts.push({ title: c.querySelector('.bp3ea-title').textContent, msg: (c.querySelector('.bp3ea-msg') || {}).textContent || '' }); }); })
  ).observe(document.body, { childList: true, subtree: true }); }"""
BAR = """id => { const h = document.querySelector('.gl-host[data-gl="' + id + '"]'); if (!h) return null; const p = h.querySelector('.gl-pend');
  return { nums: (h.querySelector('.gl-nums') || {}).textContent, w: h.querySelector('.gl-fill:not(.gl-pend)').dataset.w, pend: p ? p.style.width : '', pendSame: p ? [...p.classList].includes('gl-fill') && p.nextElementSibling.matches('.gl-fill:not(.gl-pend)') && getComputedStyle(p).filter.includes('grayscale') : false }; }"""
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900})
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    m = ctx.new_page(); m.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000)
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(3500); ov.evaluate(COLLECT)
    g = ov.evaluate(BAR, 'gm')
    rec('bar follows the site goal: ฿1,600 / ฿5,000, no grey part (%s)' % g, g and g['nums'] == '฿1,600 / ฿5,000' and g['w'] == '32.00%' and g['pend'] == '')
    gn = ov.evaluate(BAR, 'gn')
    rec('a bar without men9ch ticked keeps its own target and counts (%s)' % gn, gn and gn['nums'] == '฿0 / ฿1,000')

    # EasyDonate money adds on BP3's bar only
    OE.publish({'event': 'EVENT_ALERT', 'id': 'easydonate:e1', 'client': 'easydonate', 'payload': {'id': 'easydonate:e1', 'event': 'donation', 'platform': 'easydonate', 'username': 'อีซี่', 'amount': 400, 'amountText': '฿400', 'text': ''}})
    ov.wait_for_timeout(2500)
    g = ov.evaluate(BAR, 'gm')
    rec('EasyDonate ฿400 -> bar ฿2,000 / ฿5,000 (site still says 1600) (%s)' % g, g['nums'] == '฿2,000 / ฿5,000' and SITE['goal']['raised'] == 1600)

    # TrueMoney: waits for the name
    SITE['goal']['raised'] = 1900
    site_add(id='p_tm1', status='approved', name='', amount=300, message='', channel='truemoney', method='voucher', completed_at=None)
    ov.wait_for_timeout(2200)
    rec('TrueMoney without a name yet: no alert, waiting', not [a for a in alerts_of() if a['id'] == 'men9ch:p_tm1'])
    site_add(id='p_tm1', status='approved', name='ใจดี', amount=300, message='เป็นกำลังใจ', channel='truemoney', method='voucher', completed_at='2026-12-16T00:00:05Z')
    ov.wait_for_timeout(3500)
    al = ov.evaluate('window.__alerts'); print('   alerts', al)
    rec('TrueMoney alert once the donor gave a name: "ใจดี โดเนท ฿300" with message', al and al[-1]['title'] == 'ใจดี โดเนท ฿300' and al[-1]['msg'] == 'เป็นกำลังใจ')
    g = ov.evaluate(BAR, 'gm')
    rec('bar = site 1900 + EasyDonate 400 = ฿2,300 (%s)' % g, g['nums'] == '฿2,300 / ฿5,000')
    site_add(id='p_tm2', status='approved', name='', amount=20, message='', channel='truemoney', method='voucher', completed_at=None)
    SITE['goal']['raised'] = 1920
    ov.wait_for_timeout(6500)
    tm2 = [a for a in alerts_of() if a['id'] == 'men9ch:p_tm2']
    rec('TrueMoney with no name after the wait: alerted anyway as ผู้สนับสนุน', len(tm2) == 1 and tm2[0]['username'] == 'ผู้สนับสนุน')

    # slip transfer: alert at once, grey until approved
    n_before = len(ov.evaluate('window.__alerts'))
    SITE['pending'] = 500
    site_add(id='p_slip1', status='pending', name='โอนมา', amount=500, message='ฝากด้วย', channel='bank', method='slip')
    ov.wait_for_timeout(3500)
    al = ov.evaluate('window.__alerts')
    rec('slip transfer alerts at once while pending', len(al) == n_before + 1 and al[-1]['title'] == 'โอนมา โดเนท ฿500')
    g = ov.evaluate(BAR, 'gm')
    rec('the waiting ฿500 shows as the style\'s own fill in grey, reaching 10%% past the filled part (%s)' % g, g['nums'] == '฿2,320 / ฿5,000' and abs(float(g['pend'].rstrip('%')) - float(g['w'].rstrip('%')) - 10) < 0.01 and g['pendSame'])
    ov.locator('.gl-host[data-gl="gm"]').screenshot(path=os.path.join(OUT, 'm9_pending_bar.png'))
    SITE['pending'] = 0; SITE['goal']['raised'] = 2420
    site_add(id='p_slip1', status='approved', name='โอนมา', amount=500, message='ฝากด้วย', channel='bank', method='slip')
    ov.wait_for_timeout(3500)
    g = ov.evaluate(BAR, 'gm')
    rec('approved: grey part turns into the normal colour, ฿2,820 (%s)' % g, g['nums'] == '฿2,820 / ฿5,000' and g['pend'] == '')
    rec('approving never alerts again', len(ov.evaluate('window.__alerts')) == n_before + 1 and len([a for a in alerts_of() if a['id'] == 'men9ch:p_slip1']) == 1)
    SITE['pending'] = 100
    site_add(id='p_slip2', status='pending', name='ปลอม', amount=100, message='', channel='bank', method='slip')
    ov.wait_for_timeout(3000)
    SITE['pending'] = 0
    site_add(id='p_slip2', status='rejected', name='ปลอม', amount=100, message='', channel='bank', method='slip')
    ov.wait_for_timeout(3000)
    g = ov.evaluate(BAR, 'gm')
    rec('rejected: the grey part goes, total unchanged (%s)' % g, g['pend'] == '' and g['nums'] == '฿2,820 / ฿5,000' and len([a for a in alerts_of() if a['id'] == 'men9ch:p_slip2']) == 1)
    rec('men9ch money never enters BP3 own totals (only EasyDonate 400 there)', OE.goal_counts().get('easydonate') == 400 and OE.goal_counts().get('hiwdo') == 0)
    ov.screenshot(path=os.path.join(OUT, 'm9_obs.png'))

    # alert window: the men9ch box with the goal, and the donation alert unlocked
    stp = ctx.new_page(); stp.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); stp.set_viewport_size({'width': 1360, 'height': 900})
    stp.goto(BASE + '/index.html?popout=alerts'); stp.wait_for_timeout(3500)
    box = stp.locator('#astConn-men9ch')
    rec('alert window: men9ch box connected, shows the site goal', box.count() == 1 and 'ไมค์ใหม่' in box.text_content() and '฿2,420' in box.text_content() and stp.locator('[data-m9-refresh]').count() == 1)
    stp.screenshot(path=os.path.join(OUT, 'm9_alerts.png'))

    # no goal on the site: warning + refresh, then it comes back
    SITE['goal'] = None
    ov.wait_for_timeout(2500)
    g = ov.evaluate(BAR, 'gm')
    rec('no goal on the site: the bar falls back to its own target and BP3 counts (%s)' % g, g['nums'] == '฿400 / ฿5,000' and g['pend'] == '')
    stp.reload(); stp.wait_for_timeout(3500)
    warn = stp.locator('#astConn-men9ch [data-m9-no-goal]')
    rec('alert window warns to make a goal on the site first', warn.count() == 1 and 'ยังไม่มีเป้าหมาย' in warn.text_content())
    SITE['goal'] = {'id': 'g2', 'title': 'เป้าใหม่', 'target': 3000, 'raised': 100}
    M.interval = 3600; M.wake.set(); time.sleep(0.5)     # no automatic look: only the refresh button can find it now
    stp.locator('[data-m9-refresh]').click(); stp.wait_for_timeout(1500)
    rec('refresh finds the new goal', 'เป้าใหม่' in stp.locator('#astConn-men9ch').text_content() and stp.locator('#astConn-men9ch [data-m9-no-goal]').count() == 0)
    ov.wait_for_timeout(1500)
    g = ov.evaluate(BAR, 'gm')
    rec('bar follows the new goal: 100 + 400 = ฿500 / ฿3,000 (%s)' % g, g['nums'] == '฿500 / ฿3,000')

    # Goal settings in the Composer: men9ch offered here, with the goal note
    with m.expect_popup() as info: m.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.set_viewport_size({'width': 1500, 'height': 1000}); cp.wait_for_timeout(3000)
    cp.on('pageerror', lambda e: errs.append('composer: ' + str(e)[:150]))
    cp.evaluate("ComposerStudio.selectWidget('gm'); ComposerStudio.openWidgetSettings('gm')"); cp.wait_for_timeout(900)
    srcs = cp.evaluate("[...document.querySelectorAll('[data-gl-src]')].map(x=>[x.dataset.glSrc,x.checked])")
    note = cp.evaluate("(()=>{const n=document.querySelector('.gl-m9-note');return n?[n.dataset.glM9,n.textContent]:null})()")
    rec('Composer: men9ch is a source next to EasyDonate and Hiwdo, ticked, target from the site (%s %s)' % (srcs, note),
        srcs == [['easydonate', True], ['hiwdo', True], ['men9ch', True]] and note and note[0] == 'goal' and '฿3,000' in note[1] and cp.locator('#glTarget').count() == 0)
    rec('connection-box disconnect: the bar goes back to its own numbers', api('/api/men9ch/disconnect', {}).get('connected') is False and api('/api/goal-counts').get('men9ch_goal') is None)
    rec('no page errors %s' % errs[:3], not errs)
    b.close()

# ── staying up: site restarts, rate limits, a wrong key, more than one page, BP3 restarting ──
from datetime import datetime, timezone, timedelta
iso = lambda t: t.strftime('%Y-%m-%dT%H:%M:%S.000Z')
NOW = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
SITE['server_time'] = iso(NOW); SITE['goal'] = {'id': 'g3', 'title': 'x', 'target': 1000, 'raised': 0}
P2 = []
dat2 = Path(tmp) / 'r' / 'men9ch_alerts.dat'; dat2.parent.mkdir(); (dat2.parent / 'men9ch.enable').write_text('')
R = Men9chAlerts(dat2, P2.append, protect=lambda b: b[::-1], unprotect=lambda b: b[::-1], interval=3600, name_wait=3)
R.connect('good-secret-123'); R.stop(); time.sleep(1.5)
ids2 = lambda: [x['payload']['id'] for x in P2 if x['event'] == 'EVENT_ALERT']
SITE['down'] = 503
site_add(id='r1', status='approved', name='ระหว่างเว็บล่ม', amount=10, message='', channel='bank', method='manual', approved_at=iso(NOW))
R.poll_once(); w1 = R._wait_time(); R.poll_once(); w2 = R._wait_time()
for _ in range(6): R.poll_once()
w_max = R._wait_time()
rec('site down (503): keeps the cursor, waits 5 s then 10 s ... up to 60 s, no alert yet (%s %s %s)' % (w1, w2, w_max), w1 == 5 and w2 == 10 and w_max == 60 and not ids2() and R.cursor and R.secret)
SITE['down'] = 0
R.poll_once()
rec('site back: the donation made during the outage alerts once, back to the normal pace', ids2() == ['men9ch:r1'] and R._wait_time() == 3600 and R.state == 'connected')
SITE['down'] = 429; R.poll_once(); SITE['down'] = 0
rec('rate limited (429): waits a minute', R._wait_time() == 60)
R.poll_once()
SITE['page'] = 2
for i in range(5): site_add(id=f'pg{i}', status='approved', name=f'p{i}', amount=5, message='', channel='bank', method='manual', approved_at=iso(NOW))
site_add(id='zero', status='pending', name='ของขวัญ', amount=0, message='', channel='gift', method='')
R.poll_once(); SITE['page'] = 50
rec('more than one page: all fetched in one look; a ฿0 gift pledge is skipped (%s)' % ids2(), ids2()[1:] == [f'men9ch:pg{i}' for i in range(5)])
saved = json.loads(dat2.read_bytes()[::-1].decode('utf-8'))
rec('the cursor is saved on disk with the secret', saved.get('cursor') == R.cursor and saved.get('secret') == 'good-secret-123')
# BP3 restarts: recent donations alert, old ones (made long before) only count
site_add(id='old1', status='approved', name='เมื่อวาน', amount=5, message='', channel='bank', method='manual', approved_at=iso(NOW - timedelta(hours=20)))
site_add(id='new1', status='approved', name='เมื่อกี้', amount=5, message='', channel='bank', method='manual', approved_at=iso(NOW - timedelta(minutes=3)))
P2.clear()
R2 = Men9chAlerts(dat2, P2.append, protect=lambda b: b[::-1], unprotect=lambda b: b[::-1], interval=3600, name_wait=3)
R2.poll_once()
rec('BP3 restarted: picks up from the saved cursor; a donation from 3 minutes ago alerts, one from yesterday does not (%s)' % ids2(), ids2() == ['men9ch:new1'])
SITE['calls'].clear()
R2.secret = 'bad'; R2.poll_once(); R2.poll_once()
rec('a wrong key (401) stops polling and says to paste a new key', R2.auth_failed and 'รหัสใหม่' in R2.error and SITE['calls'] == ['401'])
R2.secret = 'good-secret-123'; R2.cursor = 'zzz'; R2.auth_failed = False
R2.poll_once()
rec('a cursor the site no longer knows: starts again from now, nothing replayed', R2.cursor == str(len(SITE['log'])) and 'badcur' in SITE['calls'] and ids2() == ['men9ch:new1'])

M.unlock.unlink()
rec('men9ch.enable removed: hidden again', M.public()['enabled'] is False and M.goal_numbers() == {})
print('ALL PASS' if all(res) else 'SOME FAILED')
srv.shutdown(); _fs.shutdown(); os._exit(0 if all(res) else 1)
