"""Event alerts v2: per platform:event settings + placement, the alert settings window, and the Composer blank layer."""
import sys, os, threading, tempfile, time, json, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True
ROOT, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, ROOT); os.chdir(ROOT)
import launch_dev, event_alert_store
from chat_bridge import chat_bridge
from chat_twitch import ChatMessage
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ThreadingHTTPServer.request_queue_size = 128
chat_bridge.translate_mode = 'off'
tmp = tempfile.mkdtemp()
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(launch_dev.LAYOUT_FILE).parent / 'user_roster.json': [_p]   # never touch the real viewer list
def _test_save_roster(data, _p=Path(launch_dev.LAYOUT_FILE).parent / 'user_roster.json'):
    import json as _j
    if isinstance(data, list) and data: _p.write_text(_j.dumps(launch_dev._merge_user_rosters(launch_dev._load_user_roster(), data), ensure_ascii=False), encoding='utf-8')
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
    """names this test injects that newly appeared in the real viewer list (the owner's own app may be writing it too)"""
    src = open(__file__, encoding='utf-8').read()
    return sorted(n for n in _real_names() - _REAL_BEFORE if n and ("'" + n + "'") in src)
import datetime as _dt
from easydonate_alerts import EasyDonateAlerts
REAL_DAT = Path(launch_dev.bot_account_dir) / 'easydonate_alerts.dat'
real_dat_before = REAL_DAT.exists()
DON = [{'id': 'old1', 'donatorName': 'เก่า1', 'amount': 50, 'donateMessage': 'old', 'createdAt': '2026-11-29T10:00:00Z'},
       {'id': 'old2', 'donatorName': 'เก่า2', 'amount': 70, 'message': 'old', 'createdAt': '2026-11-29T11:00:00Z'}]
class Fake:
    mode = ''   # '' normal, 'empty' no donations yet, 'down' EasyDonate error
    def __init__(self, key): self.key = key
    def me(self):
        if self.key != 'ezdn_v1_good': raise PermissionError('API key ไม่ถูกต้อง หรือไม่มีสิทธิ์ read:donations')
        return {'id': 'u1', 'username': 'teststreamer'}
    def donations(self):
        if self.key != 'ezdn_v1_good': raise PermissionError('API key ไม่ถูกต้อง หรือไม่มีสิทธิ์ read:donations')   # like the real API (401)
        if Fake.mode == 'down': raise RuntimeError('EasyDonate ตอบกลับ HTTP 500')
        if Fake.mode == 'empty': return {'size': 20, 'total': 0, 'histories': []}
        return {'size': 20, 'total': len(DON), 'histories': list(reversed(DON))}
launch_dev.easydonate_alerts = EasyDonateAlerts(Path(tmp) / 'easydonate_alerts.dat', launch_dev.overlay_events.publish,
    protect=lambda b: b[::-1], unprotect=lambda b: b[::-1], client_factory=Fake, interval=1)
cfg = api('/api/event-alerts/config')
for k, a in cfg['alerts'].items(): a['duration'] = 2
cfg['global']['gap'] = 0
api('/api/event-alerts/config', cfg)
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
COLLECT = """() => { window.__alerts = []; const seen = new WeakSet(); if (window.__eaObs) window.__eaObs.disconnect();
  (window.__eaObs = new MutationObserver(() => { document.querySelectorAll('.bp3ea-box').forEach(b => { if (seen.has(b)) return; seen.add(b); const c = b.querySelector('.bp3ea-card');
    window.__alerts.push({ title: c.querySelector('.bp3ea-title').textContent, msg: (c.querySelector('.bp3ea-msg') || {}).textContent || '' }); }); })
  ).observe(document.body, { childList: true, subtree: true }); }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    m = ctx.new_page(); m.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000)
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(3500); ov.evaluate(COLLECT)
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 860})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    cb = st.locator('.ast-item[data-key="easydonate:donation"] input[type=checkbox]')
    rec('EasyDonate listed but locked before connecting', st.locator('.ast-item[data-key="easydonate:donation"]').count() == 1 and cb.is_disabled() and not cb.is_checked() and st.locator('[data-conn-open=easydonate]').count() == 1)
    st.locator('[data-conn-open=easydonate]').click(); st.wait_for_timeout(300)
    st.locator('[data-conn-key=easydonate]').fill('ezdn_v1_bad'); st.locator('[data-conn-go=easydonate]').click(); st.wait_for_timeout(1200)
    rec('bad key -> error shown, still locked (%s)' % st.locator('[data-conn-msg=easydonate]').text_content(), 'API key' in st.locator('[data-conn-msg=easydonate]').text_content() and cb.is_disabled())
    st.locator('[data-conn-key=easydonate]').fill('ezdn_v1_good'); st.locator('[data-conn-go=easydonate]').click(); st.wait_for_timeout(1500)
    rec('good key -> connected with account name, checkbox enabled', 'teststreamer' in st.locator('#astConn-easydonate').text_content() and not cb.is_disabled() and cb.is_checked())
    status = api('/api/easydonate/status')
    rec('status never returns the API key %s' % status, 'ezdn_v1_good' not in json.dumps(status) and status['connected'])
    rec('key stored protected on disk (not plain)', (Path(tmp) / 'easydonate_alerts.dat').exists() and b'ezdn_v1_good' not in (Path(tmp) / 'easydonate_alerts.dat').read_bytes())
    st.wait_for_timeout(2500)
    rec('existing donations at connect time do not alert', ov.evaluate('window.__alerts.length') == 0)
    DON.append({'id': 'new1', 'referenceNo': 'AB12CD', 'donatorName': 'คนใจดี', 'amount': 150, 'donateMessage': 'สู้ๆครับ', 'createdAt': _dt.datetime.now(_dt.timezone.utc).isoformat()})
    ov.wait_for_timeout(4500)
    al = ov.evaluate('window.__alerts'); print('   alerts', al)
    rec('new donation -> OBS alert "คนใจดี โดเนท ฿150" with message', len(al) == 1 and al[0]['title'] == 'คนใจดี โดเนท ฿150' and al[0]['msg'] == 'สู้ๆครับ')
    ov.wait_for_timeout(3000)
    rec('same donation not alerted again', len(ov.evaluate('window.__alerts')) == 1)
    m.wait_for_timeout(12000)
    roster = json.loads(urllib.request.urlopen(BASE + '/api/user-roster').read())['roster']
    donor = [e for e in roster if e['username'] == 'คนใจดี']
    print('   roster', [(e['platform'], [(x.get('event'), x.get('amountText'), x.get('text')) for x in e.get('events', [])]) for e in donor])
    rec('donation saved once in User Manager (EasyDonate:คนใจดี ฿150)', len(donor) == 1 and donor[0]['platform'] == 'EasyDonate' and [(x['event'], x.get('amountText')) for x in donor[0]['events']] == [('donation', '฿150')])
    m.evaluate("window.openAuthorModal('คนใจดี', 'EasyDonate', '', '', false)"); m.wait_for_timeout(1500)
    t = m.evaluate("(() => { const w = window._popoutWindows && window._popoutWindows['author-profile']; const d = (w && !w.closed) ? w.document : document; const p = d.getElementById('paneProfTab2'); return p ? p.innerText : ''; })()")
    print('   profile', t.replace('\n', ' | ')[:120])
    rec('profile shows โดเนท ฿150', 'โดเนท' in t and '฿150' in t)
    # "ส่งทดสอบ": a sample donation alert on OBS to check its place (nothing about the account's donations)
    tmsg = st.locator('[data-conn-msg=easydonate]'); toast = st.locator('#astToast')
    rec('test button is labelled ส่งทดสอบ', st.locator('[data-conn-test=easydonate]').text_content().strip() == 'ส่งทดสอบ')
    st.locator('[data-conn-test=easydonate]').click(); st.wait_for_timeout(1500)
    rec('test button: toast at the bottom says check OBS (%s)' % toast.text_content(), toast.text_content() == 'ส่งแจ้งเตือนทดสอบแล้ว ตรวจผลที่ OBS Overlay' and 'show' in (toast.get_attribute('class') or '') and tmsg.text_content() == '')
    ov.wait_for_timeout(1500); al = ov.evaluate('window.__alerts')
    rec('test button: sample alert on OBS', len(al) == 2 and al[1]['title'] == 'ทดสอบจาก BP3 โดเนท ฿100')
    chat = m.evaluate("[...document.querySelectorAll('#chatList .chat-donation-item')].map(r => [r.querySelector('.chat-event-username').textContent, r.dataset.test === '1'])")
    rec('live chat: real donation shown, test alert not in chat (OBS only) %s' % chat, ['คนใจดี', False] in chat and not any(c[0] == 'ทดสอบจาก BP3' for c in chat))
    feed = m.evaluate("[...document.querySelectorAll('#eventsList .event-author-name')].map(e => e.textContent)")
    rec('activity list: real donation shown, test alert not listed %s' % feed[:4], 'คนใจดี' in feed and 'ทดสอบจาก BP3' not in feed)
    Fake.mode = 'empty'; ov.wait_for_timeout(2500)
    st.locator('[data-conn-test=easydonate]').click(); st.wait_for_timeout(1500); ov.wait_for_timeout(1500); al = ov.evaluate('window.__alerts')
    rec('account with no donations: same toast and sample alert (%s)' % toast.text_content(),
        toast.text_content() == 'ส่งแจ้งเตือนทดสอบแล้ว ตรวจผลที่ OBS Overlay' and len(al) == 3 and al[2]['title'] == 'ทดสอบจาก BP3 โดเนท ฿100')
    Fake.mode = 'down'; ov.wait_for_timeout(2500)
    st.locator('[data-conn-test=easydonate]').click(); st.wait_for_timeout(1500); ov.wait_for_timeout(1500)
    rec('test button when EasyDonate fails: shows the error, no alert (%s)' % tmsg.text_content(), 'HTTP 500' in tmsg.text_content() and len(ov.evaluate('window.__alerts')) == 3)
    Fake.mode = ''; m.wait_for_timeout(12000)
    roster = json.loads(urllib.request.urlopen(BASE + '/api/user-roster').read())['roster']
    rec('test alerts not saved as viewers (คนใจดี still one ฿150, no ทดสอบจาก BP3)',
        [len(e['events']) for e in roster if e['username'] == 'คนใจดี'] == [1] and not [e for e in roster if e['username'] == 'ทดสอบจาก BP3'])
    ov.wait_for_timeout(4000)
    rec('test alerts do not make the real poll alert old donations', len(ov.evaluate('window.__alerts')) == 3)
    st.locator('[data-conn-off=easydonate]').click(); st.wait_for_timeout(1200)
    rec('disconnect -> locked again, key file removed', cb.is_disabled() and not api('/api/easydonate/status')['connected'] and not (Path(tmp) / 'easydonate_alerts.dat').exists())
    st.screenshot(path=os.path.join(OUT, 'ezd_studio.png'))
    # a test donation that v3.111/v3.112 saved in the activity list is dropped when the app opens
    c2 = b.new_context(viewport={'width': 1500, 'height': 900})
    c2.add_init_script("""try { if (!sessionStorage.getItem('seeded')) { sessionStorage.setItem('seeded', '1'); localStorage.setItem('bp3_live_activity_events', JSON.stringify([
        { event: 'donation', platform: 'EasyDonate', platform_key: 'easydonate', username: 'ทดสอบจาก BP3', amount: '฿100', text: 'ทดสอบการเชื่อมต่อ', timestamp: Date.now(), time: '07:37', test: true },
        { event: 'donation', platform: 'EasyDonate', platform_key: 'easydonate', username: 'คนจริง', amount: '฿50', text: '', timestamp: Date.now() - 1000, time: '07:36' }])); } } catch (e) {}""")
    m2 = c2.new_page(); m2.on('pageerror', lambda e: errs.append('main2: ' + str(e)[:150])); m2.goto(BASE + '/index.html'); m2.wait_for_timeout(5000)
    feed2 = m2.evaluate("[...document.querySelectorAll('#eventsList .event-author-name')].map(e => e.textContent)")
    rec('old saved test donation removed from the activity list, real one kept (%s)' % feed2[:3], 'คนจริง' in feed2 and 'ทดสอบจาก BP3' not in feed2)
    c2.close()
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
rec('real data untouched (no real EasyDonate key file created, real roster still empty)', REAL_DAT.exists() == real_dat_before and not _leaked())
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
