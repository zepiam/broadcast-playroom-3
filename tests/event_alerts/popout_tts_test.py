"""Also: API key box is no password field, canvas hold animation loops, test/listen buttons show they are playing.
Alert settings opened the real way (rail button -> pop-out window that shares the main window's relay client):
settings, the "listen" button and the test buttons must still reach the main window, which reads aloud."""
import sys, os, threading, tempfile, json, urllib.request, urllib.parse
from pathlib import Path
sys.dont_write_bytecode = True
ROOT, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, ROOT); os.chdir(ROOT)
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = tempfile.mkdtemp()
launch_dev.LAYOUT_FILE = str(Path(tmp) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev._get_user_roster_paths = lambda _p=Path(tmp) / 'user_roster.json': [_p]   # never touch the real viewer list
launch_dev._save_user_roster = lambda data: None
launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': [
    {'id': 'ea1', 'type': 'event_alert', 'title': 'แจ้งเตือนอีเวนต์', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080}]}]})
said = []
class H(launch_dev.QuietHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith('/api/tts'):
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            if 'preview' not in q: said.append(q.get('text', [''])[0])
            self.send_response(204); self.end_headers(); return
        super().do_GET()
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_port}'
def api(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req).read())
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
cfg = api('/api/event-alerts/config')
for a in cfg['alerts'].values(): a.update(duration=2)
cfg['alerts']['twitch:bits'].update(ttsOn=False, ttsText='{name} ส่ง {amount}')
api('/api/event-alerts/config', cfg)
SENT = 'ผู้ชมทดสอบ ส่ง 500 บิตส์'
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', args=['--autoplay-policy=no-user-gesture-required'])
    ctx = b.new_context(viewport={'width': 1600, 'height': 950}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','true')}catch(e){}")
    m = ctx.new_page(); m.goto(BASE + '/index.html'); m.wait_for_timeout(6000)
    with ctx.expect_page() as pi: m.locator('#btnRailAlerts').click()
    st = pi.value; st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.wait_for_timeout(4000)
    rec('settings open as a pop-out sharing the main relay client', 'popout=alerts' in st.url and st.evaluate("(() => { const main = window.opener.BP3Transport, orig = main.publish; let hit = null; main.publish = function (e, p, src) { hit = [e, src === window]; }; try { window.BP3Transport.publish('EVENT_ALERT_CONFIG', {probe: 1}); } finally { main.publish = orig; } return !!hit && hit[0] === 'EVENT_ALERT_CONFIG' && hit[1]; })()"))
    st.locator('.ast-item[data-key="twitch:bits"]').click(); st.wait_for_timeout(600)
    card = st.locator('#astSettings .ast-card', has_text='อ่านออกเสียง')
    card.locator('input[type=checkbox]').first.check(); st.wait_for_timeout(1500)
    rec('ticking read-aloud in the pop-out reaches the main window', m.evaluate("window.BP3EventAlert.alertCfg('twitch:bits').ttsOn") is True)
    card.get_by_text('ฟังตัวอย่างเสียงอ่าน').click(); m.wait_for_timeout(2500)
    rec('"listen" button reads in the main window %s' % said, said == [SENT])
    said.clear(); st.locator('#astTest').click(); m.wait_for_timeout(9000)
    rec('test button without an OBS page: read once by the main window %s' % said, said == [SENT])
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(4000)
    said.clear(); ov.evaluate("window.__cards = 0; new MutationObserver(() => { window.__cards = document.querySelectorAll('.bp3ea-card').length || window.__cards; }).observe(document.body, { childList: true, subtree: true })")
    st.locator('#astTest').click(); m.wait_for_timeout(9000)
    rec('test button with an OBS page: alert shown there and read once %s' % said, ov.evaluate('window.__cards') > 0 and said == [SENT])
    # ---- settings window UX ----
    cfg2 = api('/api/event-alerts/config'); cfg2['alerts']['twitch:bits'].update(textAnim='bounce', animTarget='title', duration=3); api('/api/event-alerts/config', cfg2)
    st.reload(); st.wait_for_timeout(4000)
    st.locator('[data-conn-open=easydonate]').click(); st.wait_for_timeout(300)
    k = st.locator('[data-conn-key=easydonate]')
    rec('API key box is not a password field (no save-password prompt), still drawn as dots',
        k.get_attribute('type') == 'text' and st.evaluate("getComputedStyle(document.querySelector('[data-conn-key=easydonate]')).webkitTextSecurity") == 'disc'
        and st.locator('.ast-root input[type=password]').count() == 0)
    st.locator('.ast-item[data-key="twitch:bits"]').click(); st.wait_for_timeout(800)
    it = st.evaluate("[...document.querySelectorAll('.ast-stage .bp3ea-ta-bounce')].map(e => getComputedStyle(e).animationIterationCount)")
    rec('canvas: hold animation loops without pressing test %s' % it, it and all(x == 'infinite' for x in it))
    btn = st.locator('#astTest'); btn.click(); st.wait_for_timeout(500)
    t1, d1 = btn.text_content(), btn.is_disabled()
    rec('test button shows it is playing (%s)' % t1, 'กำลังเล่น' in t1 and d1)
    st.wait_for_timeout(1700)
    ovit = ov.evaluate("[...document.querySelectorAll('.bp3ea-card *')].map(e => getComputedStyle(e)).filter(c => /bp3ea-(wave|bounce|shake|float|pulse|wiggle)/.test(c.animationName)).map(c => c.animationIterationCount)")
    rec('OBS page hold animation stays finite %s' % ovit, ovit and all(x != 'infinite' for x in ovit))
    st.wait_for_timeout(12300)
    rec('test button back after the alert + reading (%s)' % btn.text_content(), 'ทดสอบอีเวนต์นี้' in btn.text_content() and not btn.is_disabled())
    lb = st.locator('#astSettings button', has_text='ฟังตัวอย่างเสียงอ่าน'); lb.click(); st.wait_for_timeout(300)
    rec('listen button shows it is reading (%s)' % lb.text_content() if lb.count() else 'listen button shows reading', st.locator('#astSettings button', has_text='กำลังอ่าน').count() == 1)
    st.wait_for_timeout(5000)
    rec('listen button back after the reading', st.locator('#astSettings button', has_text='ฟังตัวอย่างเสียงอ่าน').count() == 1 and st.locator('#astSettings button', has_text='กำลังอ่าน').count() == 0)
    ta = st.locator('#astTestAll'); ta.click(); st.wait_for_timeout(500)
    rec('test-all button shows it is playing (%s)' % ta.text_content(), 'กำลังเล่น' in ta.text_content() and ta.is_disabled())
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
