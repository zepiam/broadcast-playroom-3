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
cfg = api('/api/event-alerts/config')
cfg['alerts']['twitch:bits'].update(x=1200, y=100, w=500, h=200)
cfg['alerts']['twitch:sub'].update(x=100, y=700, w=600, h=200)
api('/api/event-alerts/config', cfg)
SCALE = "parseFloat(document.querySelector('.ast-stage').style.transform.replace('scale(',''))"
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1360, 'height': 860}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false');localStorage.removeItem('bp3_alert_snap')}catch(e){}")
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append(str(e)[:150]))
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    fit = st.evaluate(SCALE); w0 = st.evaluate('window.innerWidth')
    rec('starts fitted (%s, label %s)' % (round(fit, 3), st.locator('#astZoomVal').text_content()), 0.1 < fit < 1 and st.locator('#astZoomFit').get_attribute('class').count('on') == 1)
    st.evaluate("window.__prevented = []; window.addEventListener('keydown', e => { if (e.key !== 'Control') window.__prevented.push(e.defaultPrevented); }, true)")
    st.locator('.ast-viewport').hover()
    st.keyboard.press('Control+Equal'); st.wait_for_timeout(200)
    z1 = st.evaluate(SCALE)
    rec('Ctrl + zooms the canvas only (%s -> %s), browser zoom blocked %s' % (round(fit, 3), z1, st.evaluate('window.__prevented')), z1 > fit and st.evaluate('window.__prevented') == [True] and st.evaluate('window.innerWidth') == w0)
    st.keyboard.press('Control+Minus'); st.keyboard.press('Control+Minus'); st.wait_for_timeout(200)
    rec('Ctrl − zooms out (%s)' % st.evaluate(SCALE), st.evaluate(SCALE) < z1)
    st.keyboard.press('Control+Digit0'); st.wait_for_timeout(200)
    rec('Ctrl 0 -> 100%% (%s, label %s)' % (st.evaluate(SCALE), st.locator('#astZoomVal').text_content()), st.evaluate(SCALE) == 1 and st.locator('#astZoomVal').text_content() == '100%')
    rec('at 100% the canvas scrolls (bigger than the view)', st.evaluate("(() => { const v = document.querySelector('.ast-viewport'); return v.scrollWidth > v.clientWidth && v.scrollHeight > v.clientHeight; })()"))
    st.evaluate("document.querySelector('.ast-viewport').scrollTop = 0"); top0 = st.evaluate("document.querySelector('.ast-viewport').scrollTop")
    st.mouse.move(700, 500); st.mouse.wheel(0, 300); st.wait_for_timeout(300)
    rec('plain mouse wheel scrolls the canvas, no zoom', st.evaluate("document.querySelector('.ast-viewport').scrollTop") > top0 and st.evaluate(SCALE) == 1)
    st.keyboard.down('Control'); st.mouse.wheel(0, 200); st.keyboard.up('Control'); st.wait_for_timeout(300)
    rec('Ctrl + wheel down zooms out the canvas (%s)' % st.evaluate(SCALE), st.evaluate(SCALE) < 1 and st.evaluate('window.innerWidth') == w0)
    st.locator('#astZoomIn').click(); st.locator('#astZoomIn').click(); z2 = st.evaluate(SCALE)
    st.locator('#astZoomOut').click(); z3 = st.evaluate(SCALE)
    st.locator('#astZoom100').click(); z4 = st.evaluate(SCALE)
    st.locator('#astZoomFit').click(); z5 = st.evaluate(SCALE)
    rec('toolbar buttons: + (%s) − (%s) 100%% (%s) fit (%s)' % (z2, z3, z4, round(z5, 3)), z3 < z2 and z4 == 1 and abs(z5 - fit) < 0.01)
    # snap: drag twitch:sub so its left edge lands 6px from twitch:bits' left edge (1200)
    st.locator('.ast-item[data-key="twitch:sub"]').click(); st.wait_for_timeout(300)
    sc = st.evaluate(SCALE); bx = st.locator('.ast-box.sel').bounding_box()
    st.mouse.move(bx['x'] + 40, bx['y'] + 30); st.mouse.down(); st.mouse.move(bx['x'] + 40 + 1094 * sc, bx['y'] + 30 + 3 * sc, steps=10)
    guide = st.evaluate("getComputedStyle(document.querySelector('.ast-guide.v')).display")
    st.mouse.up(); st.wait_for_timeout(1200)
    a = api('/api/event-alerts/config')['alerts']['twitch:sub']
    rec('auto snap: left edge snaps to the other box edge x=1200 (got %s), guide shown while dragging (%s)' % (a['x'], guide), a['x'] == 1200 and guide == 'block')
    st.locator('#astSnap').click(); st.wait_for_timeout(200)
    rec('snap toggle off + remembered', st.locator('#astSnap').get_attribute('class').count('on') == 0 and st.evaluate("localStorage.getItem('bp3_alert_snap')") == '0')
    bx = st.locator('.ast-box.sel').bounding_box()
    st.mouse.move(bx['x'] + 40, bx['y'] + 30); st.mouse.down(); st.mouse.move(bx['x'] + 40 + 7 * sc, bx['y'] + 30, steps=6); st.mouse.up(); st.wait_for_timeout(1200)
    a2 = api('/api/event-alerts/config')['alerts']['twitch:sub']
    rec('snap off: free position (moved by ~7, got x=%s)' % a2['x'], a2['x'] not in (1200, 1210) and abs(a2['x'] - 1207) <= 2)
    st.locator('#astZoom100').click(); st.wait_for_timeout(300)
    st.locator('#astZoomFit').click(); st.wait_for_timeout(300); st.screenshot(path=os.path.join(OUT, 'zoom_toolbar.png'))
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
