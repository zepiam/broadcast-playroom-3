"""Hiwdo donations end to end: the real relay server (server/hiwdo-relay, Node) + this app + the alert settings window.

Plays Hiwdo's part by posting signed webhooks to the relay exactly as Hiwdo's guide describes. Checks: setting up from
the settings window, an alert within a second or two, User Manager record, forged / repeated / late donations ignored,
the in-app "send test", surviving an app restart, disconnect. Uses a temp viewer list and temp settings only.
"""
import sys, os, threading, tempfile, time, json, base64, hmac, hashlib, secrets, socket, subprocess, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True
ROOT, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from chat_bridge import chat_bridge
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ThreadingHTTPServer.request_queue_size = 128
chat_bridge.translate_mode = 'off'
tmp = tempfile.mkdtemp()
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(launch_dev.LAYOUT_FILE).parent / 'user_roster.json': [_p]   # never touch the real viewer list
def _test_save_roster(data, _p=Path(launch_dev.LAYOUT_FILE).parent / 'user_roster.json'):
    if isinstance(data, list) and data: _p.write_text(json.dumps(launch_dev._merge_user_rosters(launch_dev._load_user_roster(), data), ensure_ascii=False), encoding='utf-8')
launch_dev._save_user_roster = _test_save_roster
launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': [
    {'id': 'ea1', 'type': 'event_alert', 'title': 'แจ้งเตือนอีเวนต์', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080}]}]})
class H(launch_dev.QuietHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith('/api/tts'):
            self.send_response(204); self.end_headers(); return
        super().do_GET()
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_port}'
def api(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req).read())
REAL = [Path(ROOT).parent / 'data' / 'user_roster.json', Path(os.path.expandvars(r'%LOCALAPPDATA%\BroadcastPlayroom3\user_roster.json')),
        Path(os.path.expandvars(r'%LOCALAPPDATA%\BroadcastPlayroom3\settings_backup\user_roster.json')), Path(ROOT) / 'data' / 'user_roster.json']
def _real_names():
    out = set()
    for q in REAL:
        try:
            for e in json.loads(q.read_text(encoding='utf-8') or '[]'):
                if isinstance(e, dict): out.add(str(e.get('username', '')))
        except Exception: pass
    return out
_REAL_BEFORE = _real_names()
def _leaked():
    src = open(__file__, encoding='utf-8').read()
    return sorted(n for n in _real_names() - _REAL_BEFORE if n and ("'" + n + "'") in src)

# ---- the relay (real Node server, temp data folder) -------------------------------------------------------------------
RELAY_DIR = Path(ROOT) / 'server' / 'hiwdo-relay'
if not (RELAY_DIR / 'dist' / 'src' / 'server.js').exists():
    if not (RELAY_DIR / 'node_modules').exists():
        subprocess.run(['npm.cmd', 'install', '--no-audit', '--no-fund'], cwd=RELAY_DIR, check=True, capture_output=True)
    subprocess.run(['npm.cmd', 'run', 'build'], cwd=RELAY_DIR, check=True, capture_output=True)
with socket.socket() as s_:
    s_.bind(('127.0.0.1', 0)); RELAY_PORT = s_.getsockname()[1]
relay_data = Path(tmp) / 'relay-data'
relay = subprocess.Popen(['node', str(RELAY_DIR / 'dist' / 'src' / 'server.js')], cwd=RELAY_DIR,
                         env=dict(os.environ, PORT=str(RELAY_PORT), HOST='127.0.0.1', DATA_DIR=str(relay_data)),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
RELAY = f'http://127.0.0.1:{RELAY_PORT}'
for _ in range(50):
    try:
        urllib.request.urlopen(RELAY + '/health', timeout=1); break
    except Exception:
        time.sleep(0.2)

import hiwdo_alerts
from hiwdo_alerts import HiwdoAlerts
REAL_DAT = Path(launch_dev.bot_account_dir) / 'hiwdo_alerts.dat'
real_dat_before = REAL_DAT.exists()
PROTECT = dict(protect=lambda b: b[::-1], unprotect=lambda b: b[::-1])
DAT = Path(tmp) / 'hiwdo_alerts.dat'
launch_dev.hiwdo_alerts = HiwdoAlerts(DAT, launch_dev.overlay_events.publish, **PROTECT)
SECRET = 'hw_' + secrets.token_hex(24)
# a fake EasyDonate (same as ezd_test) so both donation services can be connected at once
import datetime as _dt
from easydonate_alerts import EasyDonateAlerts
EZD = []
class FakeEzd:
    def __init__(self, key): self.key = key
    def me(self): return {'id': 'u1', 'username': 'teststreamer'}
    def donations(self): return {'size': 20, 'total': len(EZD), 'histories': list(reversed(EZD))}
launch_dev.easydonate_alerts = EasyDonateAlerts(Path(tmp) / 'easydonate_alerts.dat', launch_dev.overlay_events.publish, client_factory=FakeEzd, interval=1, **PROTECT)

def hiwdo_send(url, name, amount, message='', ref=None, when=None, secret=SECRET):
    """what Hiwdo does: POST {"data": base64(JSON)} with X-Hiwdo-Signature = sha256=HMAC(secret, body)"""
    d = {'ref': ref or secrets.token_hex(16), 'donatorName': name, 'amount': amount, 'message': message, 'paymentMethod': 'bank',
         'time': int((when or time.time()) * 1000)}
    body = json.dumps({'data': base64.b64encode(json.dumps(d, ensure_ascii=False).encode()).decode()}).encode()
    sig = 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json', 'User-Agent': 'Hiwdo-Webhook/1', 'X-Hiwdo-Signature': sig})
    return urllib.request.urlopen(req, timeout=5).status, d['ref']

cfg = api('/api/event-alerts/config')
for k, a in cfg['alerts'].items(): a['duration'] = 2
cfg['global']['gap'] = 0
api('/api/event-alerts/config', cfg)
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
COLLECT = """() => { window.__alerts = []; const seen = new WeakSet(); if (window.__eaObs) window.__eaObs.disconnect();
  (window.__eaObs = new MutationObserver(() => { document.querySelectorAll('.bp3ea-box').forEach(b => { if (seen.has(b)) return; seen.add(b); const c = b.querySelector('.bp3ea-card');
    window.__alerts.push({ title: c.querySelector('.bp3ea-title').textContent, msg: (c.querySelector('.bp3ea-msg') || {}).textContent || '', t: Date.now() }); }); })
  ).observe(document.body, { childList: true, subtree: true }); }"""
def roster_events(name):
    roster = json.loads(urllib.request.urlopen(BASE + '/api/user-roster').read())['roster']
    return [e for e in roster if e['username'] == name]
try:
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
        ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
        m = ctx.new_page(); m.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000)
        ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(3500); ov.evaluate(COLLECT)
        st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 860})
        st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
        st.wait_for_selector('#astConn-hiwdo', timeout=15000)
        cb = st.locator('.ast-item[data-key="easydonate:donation"] input[type=checkbox]')
        rec('one donation alert, Hiwdo connection in the same group as EasyDonate, locked before connecting',
            st.locator('.ast-item[data-key="easydonate:donation"]').count() == 1 and st.locator('.ast-item[data-key^="hiwdo"]').count() == 0
            and cb.is_disabled() and st.evaluate("(() => { const e = document.getElementById('astConn-easydonate'); return !!e && e.nextElementSibling && e.nextElementSibling.id === 'astConn-hiwdo'; })()"))

        # step 1: relay address -> webhook link
        st.locator('[data-conn-open=hiwdo]').click(); st.wait_for_timeout(300)
        pub = api('/api/hiwdo/status')
        rec('built-in relay is the default and the server box stays hidden (%s)' % pub.get('default_relay_url'),
            pub.get('default_relay_url') == hiwdo_alerts.DEFAULT_RELAY_URL != '' and st.locator('[data-hiwdo-server]').count() == 0
            and st.locator('[data-hiwdo-other]').count() == 1)
        st.locator('[data-hiwdo-other]').click(); st.wait_for_timeout(300)   # this test uses its own local relay
        st.locator('[data-hiwdo-server]').fill('http://example.com'); st.locator('[data-hiwdo-prepare]').click(); st.wait_for_timeout(800)
        rec('plain http to a public host is refused', 'https://' in st.locator('[data-conn-msg=hiwdo]').text_content())
        st.locator('[data-hiwdo-server]').fill(RELAY); st.locator('[data-hiwdo-prepare]').click(); st.wait_for_timeout(1500)
        url = st.locator('[data-hiwdo-url]').input_value()
        rec('webhook link made on the relay (%s)' % url, url.startswith(RELAY + '/hiwdo/') and len(url.rsplit('/', 1)[1]) == 32)
        rec('still locked until the secret is in', cb.is_disabled())
        # step 2: secret
        st.locator('[data-conn-key=hiwdo]').fill('not-a-secret'); st.locator('[data-conn-go=hiwdo]').click(); st.wait_for_timeout(800)
        rec('a value without hw_ is refused', 'hw_' in st.locator('[data-conn-msg=hiwdo]').text_content() and cb.is_disabled())
        st.locator('[data-conn-key=hiwdo]').fill(SECRET); st.locator('[data-conn-go=hiwdo]').click(); st.wait_for_timeout(1500)
        rec('Hiwdo alone opens the donation alert (EasyDonate not connected)', not cb.is_disabled() and cb.is_checked() and not api('/api/easydonate/status')['connected'])
        status = api('/api/hiwdo/status')
        rec('status never returns the secret or the read key', SECRET not in json.dumps(status) and launch_dev.hiwdo_alerts.read_key not in json.dumps(status))
        rec('settings stored protected on disk (not plain)', DAT.exists() and SECRET.encode() not in DAT.read_bytes())
        rec('the relay never got the secret', not any(SECRET in f.read_text(encoding='utf-8', errors='ignore') for f in relay_data.glob('*.json')))
        st.wait_for_timeout(1500)
        rec('shows "not received yet" hint before the first donation', 'ยังไม่เคยได้รับโดเนท' in st.locator('#astConn-hiwdo').text_content())

        # a donation (as Hiwdo sends it)
        t0 = time.time(); code, ref1 = hiwdo_send(url, 'ต้นกล้า', 100, 'สู้ ๆ นะ')
        ov.wait_for_function('window.__alerts.length >= 1', timeout=8000)
        took = ov.evaluate('window.__alerts[0].t') / 1000 - t0
        al = ov.evaluate('window.__alerts'); print('   alerts', al)
        rec(f'donation -> OBS alert "ต้นกล้า โดเนท ฿100" in {took:.1f} s', code == 200 and al[0]['title'] == 'ต้นกล้า โดเนท ฿100' and al[0]['msg'] == 'สู้ ๆ นะ' and took < 4)
        # the same webhook again (Hiwdo retries when it didn't get its 200 in time)
        hiwdo_send(url, 'ต้นกล้า', 100, 'สู้ ๆ นะ', ref=ref1)
        # late: Hiwdo kept retrying while the app was closed
        hiwdo_send(url, 'มาช้า', 50, 'late', when=time.time() - 3600)
        ov.wait_for_timeout(1500)
        # forged: right shape, wrong secret
        hiwdo_send(url, 'ปลอม', 99999, 'fake', secret='hw_' + secrets.token_hex(24))
        ov.wait_for_timeout(4000)
        al = ov.evaluate('window.__alerts')
        rec('repeated, forged and hours-old donations do not alert (%d alerts)' % len(al), len(al) == 1)
        st2 = api('/api/hiwdo/status')
        rec('a forged donation shows the secret warning %s' % st2.get('error'), st2['state'] == 'error' and 'Secret' in st2['error'])
        hiwdo_send(url, 'คนที่สอง', 20.5, '')
        ov.wait_for_function('window.__alerts.length >= 2', timeout=8000)
        al = ov.evaluate('window.__alerts')
        rec('next real donation alerts and clears the warning (฿20.50)', al[1]['title'] == 'คนที่สอง โดเนท ฿20.50' and api('/api/hiwdo/status')['state'] == 'connected')
        rec('relay deleted what the app handled', sum(len(json.loads(f.read_text(encoding='utf-8'))['items']) for f in relay_data.glob('*.json')) <= 1)
        m.wait_for_timeout(12000)
        donor = roster_events('ต้นกล้า')
        print('   roster', [(e['platform'], [(x.get('event'), x.get('amountText')) for x in e.get('events', [])]) for e in donor])
        rec('donation saved once in User Manager (Hiwdo:ต้นกล้า ฿100)', len(donor) == 1 and donor[0]['platform'] == 'Hiwdo' and [(x['event'], x.get('amountText')) for x in donor[0]['events']] == [('donation', '฿100')])
        rec('forged / late donors not in User Manager', not roster_events('ปลอม') and not roster_events('มาช้า'))

        # in-app "send test": through the relay and back, not saved as a viewer
        st.locator('[data-hiwdo-test]').click()
        ov.wait_for_function('window.__alerts.length >= 3', timeout=8000)
        al = ov.evaluate('window.__alerts')
        rec('send test -> alert "ทดสอบจาก BP3 โดเนท ฿100"', al[2]['title'] == 'ทดสอบจาก BP3 โดเนท ฿100')
        rec('send test -> toast says check OBS', st.locator('#astToast').text_content() == 'ส่งแจ้งเตือนทดสอบแล้ว ตรวจผลที่ OBS Overlay')
        # Hiwdo's own test button
        hiwdo_send(url, 'ทดสอบจาก Hiwdo', 100, 'ทดสอบ webhook')
        ov.wait_for_function('window.__alerts.length >= 4', timeout=8000)
        m.wait_for_timeout(6000)
        rec('test donations show but are not saved as viewers', not roster_events('ทดสอบจาก BP3') and not roster_events('ทดสอบจาก Hiwdo'))

        # app restart: settings come back, pulling resumes, nothing shown twice
        launch_dev.hiwdo_alerts.stop()
        launch_dev.hiwdo_alerts = HiwdoAlerts(DAT, launch_dev.overlay_events.publish, **PROTECT)
        rec('after restart: still connected with the same link', launch_dev.hiwdo_alerts.public()['connected'] and launch_dev.hiwdo_alerts.public()['webhook_url'] == url)
        hiwdo_send(url, 'ระหว่างปิด', 40, 'sent while the app was restarting')
        launch_dev.hiwdo_alerts.start()
        ov.wait_for_function('window.__alerts.length >= 5', timeout=10000); ov.wait_for_timeout(2500)
        al = ov.evaluate('window.__alerts')
        rec('donation sent during the restart arrives once, nothing older repeats', [a['title'] for a in al[4:]] == ['ระหว่างปิด โดเนท ฿40'])

        # EasyDonate connected at the same time: both feed the same alert
        st.locator('[data-conn-open=easydonate]').click(); st.wait_for_timeout(300)
        st.locator('[data-conn-key=easydonate]').fill('ezdn_v1_good'); st.locator('[data-conn-go=easydonate]').click(); st.wait_for_timeout(1500)
        rec('EasyDonate and Hiwdo connected together', api('/api/easydonate/status')['connected'] and api('/api/hiwdo/status')['connected'])
        st.wait_for_timeout(2500)   # EasyDonate's first look only remembers what is there
        EZD.append({'id': 'ezd1', 'donatorName': 'จากอีซี่', 'amount': 70, 'donateMessage': 'ขอบคุณที่ไลฟ์ครับ', 'createdAt': _dt.datetime.now(_dt.timezone.utc).isoformat()})
        hiwdo_send(url, 'จากฮิวโด', 30, 'เป็นกำลังใจให้นะ')
        ov.wait_for_selector('.bp3ea-box', timeout=12000); ov.wait_for_timeout(900)   # alert on screen: picture for the owner
        try:
            ov.evaluate("(() => { const st = document.createElement('style'); st.textContent = 'html, body { background: #2b2d31 !important; }'; document.head.append(st); })()")   # the overlay is transparent in OBS; grey only for the picture
            ov.screenshot(path=os.path.join(OUT, 'donation_alert_obs.png'))
        except Exception as e: print('   (alert screenshot skipped)', e)
        ov.wait_for_function('window.__alerts.length >= 7', timeout=12000); ov.wait_for_timeout(1500)
        titles = sorted(a['title'] for a in ov.evaluate('window.__alerts')[5:])
        rec('both services alert with the same donation alert %s' % titles, titles == sorted(['จากฮิวโด โดเนท ฿30', 'จากอีซี่ โดเนท ฿70']))
        # home page activity list: each donation, labelled with the service it came through
        m.wait_for_timeout(1500)
        feed = m.evaluate("""() => [...document.querySelectorAll('#eventsList .event-box')].map(r => ({ p: r.dataset.platform,
            a: (r.querySelector('.event-action-text') || {}).textContent, n: (r.querySelector('.event-author-name') || {}).textContent,
            amt: (r.querySelector('.event-amount-pill') || {}).textContent, test: !!r.querySelector('.event-test-tag') }))""")
        print('   activity', feed[:6])
        rec('home activity list: "โดเนทผ่าน Hiwdo" ฿30 and "โดเนทผ่าน EasyDonate" ฿70',
            any(f['p'] == 'hiwdo' and f['a'] == 'โดเนทผ่าน Hiwdo' and f['n'] == 'จากฮิวโด' and f['amt'] == '฿30' for f in feed)
            and any(f['p'] == 'easydonate' and f['a'] == 'โดเนทผ่าน EasyDonate' and f['n'] == 'จากอีซี่' and f['amt'] == '฿70' for f in feed))
        rec('test donation in the activity list only with the "ทดสอบ" tag; real ones untagged',
            any(f['n'] == 'ทดสอบจาก BP3' and f['test'] for f in feed) and not any(f['test'] for f in feed if f['n'] in ('จากฮิวโด', 'จากอีซี่', 'ต้นกล้า')))
        chat = m.evaluate("""() => [...document.querySelectorAll('#chatList .chat-donation-item')].map(r => ({ n: r.querySelector('.chat-event-username').textContent,
            a: r.querySelector('.chat-event-action').textContent, msg: (r.querySelector('.chat-event-msg') || {}).textContent || '', test: r.dataset.test === '1' }))""")
        print('   chat', chat[-6:])
        rec('live chat: "โดเนท ฿30 ผ่าน Hiwdo" and "โดเนท ฿70 ผ่าน EasyDonate" with the message',
            any(c['n'] == 'จากฮิวโด' and c['a'] == 'โดเนท ฿30 ผ่าน Hiwdo' and c['msg'] == 'เป็นกำลังใจให้นะ' and not c['test'] for c in chat)
            and any(c['n'] == 'จากอีซี่' and c['a'] == 'โดเนท ฿70 ผ่าน EasyDonate' and c['msg'] == 'ขอบคุณที่ไลฟ์ครับ' for c in chat))
        rec('live chat: each donation once, test donation tagged', [c['n'] for c in chat].count('จากฮิวโด') == 1 and any(c['n'] == 'ทดสอบจาก BP3' and c['test'] for c in chat))
        try:
            m.evaluate("(() => { const l = document.getElementById('chatList'); l.scrollTop = l.scrollHeight; })()"); m.wait_for_timeout(300)
            m.locator('#chatList').screenshot(path=os.path.join(OUT, 'donation_live_chat.png'))
        except Exception as e: print('   (chat screenshot skipped)', e)
        try:
            m.evaluate("(() => { const l = document.getElementById('eventsList'); let e = l; while (e && e !== document.body) { if (getComputedStyle(e).display === 'none') { (window.toggleEventsPanel || (() => {}))(); break; } e = e.parentElement; } })()")
            m.wait_for_timeout(600); m.locator('#eventsList').scroll_into_view_if_needed()
            box = m.locator('#eventsList').bounding_box()
            m.screenshot(path=os.path.join(OUT, 'donation_activity_list.png'), clip={'x': max(0, box['x'] - 8), 'y': max(0, box['y'] - 40), 'width': box['width'] + 16, 'height': min(box['height'] + 48, 520)})
        except Exception as e: print('   (activity screenshot skipped)', e)
        # donor profile history says which service
        pages_before = len(ctx.pages)
        m.evaluate("window.openAuthorModal('ต้นกล้า', 'Hiwdo', '', '', false)"); m.wait_for_timeout(1800)
        m.evaluate("(window.switchProfTab || (() => {}))(2)"); m.wait_for_timeout(400)
        prof = ctx.pages[-1] if len(ctx.pages) > pages_before else m
        t = prof.evaluate("(() => { const w = window._popoutWindows && window._popoutWindows['author-profile']; const d = (w && !w.closed) ? w.document : document; const p = d.getElementById('paneProfTab2'); return p ? p.innerText : ''; })()")
        print('   profile', t.replace(chr(10), ' | ')[:160])
        rec('donor profile history: "โดเนทผ่าน Hiwdo" ฿100', 'โดเนทผ่าน Hiwdo' in t and '฿100' in t)
        try:
            try: prof.locator('#btnProfTab2').click(timeout=3000)
            except Exception: prof.evaluate("(window.switchProfTab || window.opener?.switchProfTab || (() => {}))(2)")
            prof.wait_for_timeout(500); prof.screenshot(path=os.path.join(OUT, 'donation_donor_profile.png'))
        except Exception as e: print('   (profile screenshot skipped)', e)
        try: prof.evaluate("(() => { const w = window._popoutWindows && window._popoutWindows['author-profile']; if (w && !w.closed) w.close(); })()")
        except Exception: pass
        st.screenshot(path=os.path.join(OUT, 'hiwdo_studio.png'))
        st.locator('[data-conn-off=hiwdo]').click(); st.wait_for_timeout(1200)
        rec('Hiwdo disconnected: settings file removed, alert stays on for EasyDonate', not cb.is_disabled() and not api('/api/hiwdo/status')['connected'] and not DAT.exists())
        st.locator('[data-conn-off=easydonate]').click(); st.wait_for_timeout(1200)
        rec('both disconnected -> donation alert locked again', cb.is_disabled())
        rec('no page errors %s' % errs[:3], not errs)
        b.close()
finally:
    for svc in (launch_dev.hiwdo_alerts, launch_dev.easydonate_alerts):
        try:
            svc.stop()
        except Exception:
            pass
    relay.terminate()
rec('real data untouched (no real Hiwdo settings file created, real roster unchanged)', REAL_DAT.exists() == real_dat_before and not _leaked())
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
