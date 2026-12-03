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
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
def post(path, body, origin=None):
    h = {'Content-Type': 'application/json'}
    if origin: h['Origin'] = origin
    try:
        r = urllib.request.urlopen(urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=h)); return r.status
    except urllib.error.HTTPError as e:
        return e.code
import urllib.error
cfg = api('/api/event-alerts/config')
for path, body in [('/api/event-alerts/config', cfg), ('/api/easydonate/disconnect', {}), ('/api/streamlabs/disconnect', {}), ('/api/streamlabs/login', {})]:
    rec('web page from another site is refused on %s' % path, post(path, body, 'https://evil.example') == 403)
rec('the app itself (127.0.0.1 origin) may save settings', post('/api/event-alerts/config', cfg, BASE) == 200)
import updater, inspect
src = inspect.getsource(updater)
rec('updater backs up event_alerts.json + connection files (both lists)', src.count("'event_alerts.json', 'easydonate_alerts.dat', 'streamlabs_alerts.dat', 'hiwdo_alerts.dat', 'hiwdo_seen.json'") == 2)
import streamlabs_oauth, socket as _s
blocker = _s.socket();
try:
    blocker.bind(('127.0.0.1', streamlabs_oauth.REDIRECT_PORT)); blocker.listen(1)
    os.environ['BP3_STREAMLABS_CLIENT_ID'] = os.environ.get('BP3_STREAMLABS_CLIENT_ID') or 'x'
    streamlabs_oauth.AUTH_URL = 'http://127.0.0.1:9/authorize'; streamlabs_oauth.TOKEN_URL = 'http://127.0.0.1:9/t'; streamlabs_oauth.SOCKET_TOKEN_URL = 'http://127.0.0.1:9/s'
    try:
        streamlabs_oauth.login(timeout=1, open_browser=lambda u: None); msg = 'no error'
    except Exception as e:
        msg = str(e)
    rec('busy login port -> clear Thai message (%s)' % msg[:60], 'พอร์ต' in msg and str(streamlabs_oauth.REDIRECT_PORT) in msg)
finally:
    blocker.close()
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 860})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    rec('no warning while a page has the alert widget', st.locator('#astNoWidget').is_hidden())
    launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': []}]})
    st.reload(); st.wait_for_timeout(3500)
    rec('warning shown when no page has the alert widget', st.locator('#astNoWidget').is_visible())
    st.locator('#astTest').click(); st.wait_for_timeout(900); tt = st.locator('#astToast'); shown = lambda: 'show' in (tt.get_attribute('class') or '').split()
    rec('test press with no alert widget: toast says add the alert widget first (%s)' % tt.text_content()[:50],
        shown() and 'Overlay Composer ก่อน' in tt.text_content() and 'warn' in (tt.get_attribute('class') or ''))
    launch_dev.save_layout({'activePageId': 'page-1', 'pages': [{'id': 'page-1', 'name': 'หน้า 1', 'widgets': [{'id': 'ea1', 'type': 'event_alert', 'title': 'x', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080}]}]})
    st.evaluate("window.dispatchEvent(new Event('focus'))"); st.wait_for_timeout(1200)
    rec('warning goes away by itself after the widget is saved (no reopen)', st.locator('#astNoWidget').is_hidden())
    st.wait_for_timeout(4000); st.locator('#astTestAll').click(); st.wait_for_timeout(900)
    rec('test press with the widget: toast says check OBS (%s)' % tt.text_content(),
        shown() and tt.text_content() == 'ส่งแจ้งเตือนทดสอบแล้ว ตรวจผลที่ OBS Overlay' and 'warn' not in (tt.get_attribute('class') or ''))
    st.wait_for_timeout(3000)
    rec('toast still up after 3 s, countdown line shrinking', shown() and 0 < st.evaluate("document.querySelector('.ast-toast-bar').getBoundingClientRect().width") < st.evaluate("document.getElementById('astToast').getBoundingClientRect().width"))
    tt.click(); st.wait_for_timeout(400)
    rec('click closes the toast at once', not shown())
    rec('toast sits above the bottom buttons, covers none of them', st.evaluate("""(() => { const t = document.getElementById('astToast').getBoundingClientRect();
        return [...document.querySelectorAll('button')].filter(b => b.offsetParent).every(b => { const r = b.getBoundingClientRect(); return r.bottom <= t.top || r.top >= t.bottom || r.right <= t.left || r.left >= t.right; }); })()"""))
    st.wait_for_function("!document.querySelector('#astTest').disabled", timeout=30000); st.locator('#astTest').click(); st.wait_for_timeout(10800)
    rec('toast closes by itself after 10 s', not shown())
    comp = ctx.new_page(); comp.on('pageerror', lambda e: errs.append('composer: ' + str(e)[:150]))
    comp.goto(BASE + '/index.html?popout=composer'); comp.wait_for_timeout(5000)
    exported = comp.evaluate("""(async () => { let text = null; const o = URL.createObjectURL; URL.createObjectURL = (blob) => { blob.text().then(t => text = t); return 'blob:x'; };
        await window.ComposerStudio.exportProfile(); await new Promise(r => setTimeout(r, 300)); URL.createObjectURL = o; return text; })()""")
    data = json.loads(exported or '{}')
    rec('profile export contains the alert settings', bool(data.get('eventAlerts', {}).get('alerts', {}).get('twitch:sub')))
    data['eventAlerts']['alerts']['twitch:sub']['x'] = 321; data['eventAlerts']['alerts']['twitch:sub']['title'] = '{name} มาแล้ว'
    imp = comp.evaluate("(src) => window.ComposerStudio.importProfile ? window.ComposerStudio.importProfile(src) : 'missing'", data)
    comp.wait_for_timeout(800)
    got = api('/api/event-alerts/config')['alerts']['twitch:sub']
    rec('profile import restores the alert settings (%s, x=%s)' % (imp, got['x']), imp is True and got['x'] == 321 and got['title'] == '{name} มาแล้ว')
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
