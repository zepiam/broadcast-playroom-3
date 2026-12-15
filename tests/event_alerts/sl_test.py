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
import queue as _q
from streamlabs_alerts import StreamlabsAlerts
REAL_DAT = Path(launch_dev.bot_account_dir) / 'streamlabs_alerts.dat'
real_dat_before = REAL_DAT.exists()
LIVE = []   # queues of currently open "good" sockets
class FakeWS:
    def __init__(self, url):
        self.q = _q.Queue(); self.t = 10; self.url = url
        self.q.put('0{"sid":"abc","pingInterval":25000,"pingTimeout":5000}')
        if 'token=good-token' in url:
            self.q.put('40'); LIVE.append(self)
        else:
            self.q.put('44{"message":"Invalid token"}')
    def settimeout(self, t): self.t = t
    def recv(self):
        try: return self.q.get(timeout=self.t)
        except _q.Empty: raise TimeoutError('timed out')
    def send(self, x): pass
    def close(self):
        if self in LIVE: LIVE.remove(self)
def push(obj):
    for w in list(LIVE): w.q.put('42' + json.dumps(['event', obj]))

import streamlabs_oauth, types as _types, urllib.parse as _up
from http.server import BaseHTTPRequestHandler as _BH
class _FakeSL(_BH):
    def log_message(self, *a): pass
    def do_GET(self):
        u = _up.urlparse(self.path); q = _up.parse_qs(u.query)
        if u.path == '/authorize':
            assert q['scope'] == ['socket.token']
            self.send_response(302); self.send_header('Location', q['redirect_uri'][0] + '?' + _up.urlencode({'code': 'abc', 'state': q['state'][0]})); self.end_headers()
        elif u.path == '/socket/token' and _up.parse_qs(u.query).get('access_token') == ['acc'] and self.headers.get('Authorization') == 'Bearer acc':
            b = json.dumps({'socket_token': 'good-token'}).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        else: self.send_response(403); self.end_headers()
    def do_POST(self):
        body = _up.parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode())
        ok = body.get('code') == ['abc'] and body.get('client_secret') == ['sec'] and body.get('grant_type') == ['authorization_code']
        b = json.dumps({'access_token': 'acc'} if ok else {}).encode(); self.send_response(200 if ok else 400); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
_fsl = ThreadingHTTPServer(('127.0.0.1', 0), _FakeSL); threading.Thread(target=_fsl.serve_forever, daemon=True).start()
_FB = 'http://127.0.0.1:%d' % _fsl.server_port
streamlabs_oauth.AUTH_URL = _FB + '/authorize'; streamlabs_oauth.TOKEN_URL = _FB + '/token'; streamlabs_oauth.SOCKET_TOKEN_URL = _FB + '/socket/token'
OPENED = []
def _fake_browser(url):   # the "user" approves on the Streamlabs page, which redirects back to the app
    OPENED.append(url); threading.Thread(target=lambda: urllib.request.urlopen(url, timeout=10).read(), daemon=True).start()
FakeOAuth = _types.SimpleNamespace(available=lambda: True, login=lambda: streamlabs_oauth.login(timeout=30, open_browser=_fake_browser))
os.environ['BP3_STREAMLABS_CLIENT_ID'] = 'cid'; os.environ['BP3_STREAMLABS_CLIENT_SECRET'] = 'sec'
launch_dev.streamlabs_alerts = StreamlabsAlerts(Path(tmp) / 'streamlabs_alerts.dat', launch_dev.overlay_events.publish,
    protect=lambda b: b[::-1], unprotect=lambda b: b[::-1], socket_factory=FakeWS, oauth=FakeOAuth)
cfg = api('/api/event-alerts/config')
for k, a in cfg['alerts'].items(): a['duration'] = 2
cfg['global']['gap'] = 0
api('/api/event-alerts/config', cfg)
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
COLLECT = """() => { window.__alerts = []; const seen = new WeakSet(); if (window.__eaObs) window.__eaObs.disconnect();
  (window.__eaObs = new MutationObserver(() => { document.querySelectorAll('.bp3ea-box').forEach(b => { if (seen.has(b)) return; seen.add(b); const c = b.querySelector('.bp3ea-card');
    window.__alerts.push({ title: c.querySelector('.bp3ea-title').textContent }); }); })
  ).observe(document.body, { childList: true, subtree: true }); }"""
FOLLOWS = ['twitch:follow', 'youtube:follow', 'kick:follow']
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    m = ctx.new_page(); m.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000)
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(3500); ov.evaluate(COLLECT)
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 900})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    cbs = lambda: [st.locator(f'.ast-item[data-key="{k}"] input[type=checkbox]') for k in FOLLOWS]
    rec('3 follow alerts listed and locked with Streamlabs note', all(c.count() == 1 and c.is_disabled() and not c.is_checked() for c in cbs()) and st.locator('.ast-item[data-key="kick:follow"]').text_content().count('Streamlabs') == 1)
    rec('other alerts are not locked', not st.locator('.ast-item[data-key="twitch:sub"] input[type=checkbox]').is_disabled())
    st.screenshot(path=os.path.join(OUT, 'sl_locked.png'))
    # v3.147: the steps, the page button and 📋 paste show at once, no extra click
    # v3.154: a small yellow "how to copy" link under the open-page button plays the owner's clip in a box
    how = st.locator('[data-conn-howto=streamlabs]')
    rec('how-to link sits right under the open-page button, yellow', how.count() == 1 and 'API Tokens' in how.text_content()
        and st.evaluate("() => { const l = document.querySelector('[data-conn-link=streamlabs]'); return l.nextElementSibling && l.nextElementSibling.dataset.connHowto === 'streamlabs'; }")
        and how.evaluate("e => getComputedStyle(e).color") == 'rgb(251, 191, 36)')
    how.click(); st.wait_for_timeout(1500)
    vid = st.evaluate("() => { const v = document.querySelector('.ast-vid-ov video'); return v ? {ok: v.readyState >= 2 && !v.error, t: v.currentTime, w: v.videoWidth, h: v.videoHeight, loop: v.loop, muted: v.muted} : null; }")
    rec('how-to box plays the clip, muted and looping (%s)' % vid, bool(vid) and vid['ok'] and vid['w'] > 0 and vid['t'] > 0 and vid['loop'] and vid['muted'])
    top = st.evaluate("""() => { const o = document.querySelector('.ast-vid-ov'); if (!o) return null; const r = o.getBoundingClientRect(), cs = getComputedStyle(o);
      const hit = document.elementFromPoint(innerWidth / 2, innerHeight / 2); return {r: [r.x, r.y, r.width, r.height], pos: cs.position, z: cs.zIndex, parent: o.parentElement.tagName, onTop: !!hit && o.contains(hit), hit: hit && (hit.id || hit.className) }; }""")
    rec('how-to box covers the window and is on top (%s)' % top, bool(top) and top['onTop'] and top['r'][2] >= 1300)
    st.screenshot(path=os.path.join(OUT, 'sl_howto.png'))
    st.keyboard.press('Escape'); st.wait_for_timeout(200)
    rec('Escape closes only the box, the alert window stays open', st.locator('.ast-vid-ov').count() == 0 and st.locator('#win-alerts.active').count() == 1)
    how.click(timeout=5000); st.wait_for_timeout(300); st.locator('.ast-vid-x').click(timeout=5000); st.wait_for_timeout(200)
    rec('✕ closes the box', st.locator('.ast-vid-ov').count() == 0 and st.locator('#win-alerts.active').count() == 1)
    how.click(); st.wait_for_timeout(300); st.mouse.click(5, 5); st.wait_for_timeout(200)
    rec('clicking outside closes the box', st.locator('.ast-vid-ov').count() == 0 and st.locator('#win-alerts.active').count() == 1)
    # the box left open when its window is closed another way must not block Esc for the rest of the app
    how.click(); st.wait_for_timeout(300)
    st.evaluate("() => { closeToolWindow('alerts'); const m = document.createElement('div'); m.className = 'modal-backdrop active'; m.id = 'tEscProbe'; document.body.append(m); }")
    st.wait_for_timeout(200); st.keyboard.press('Escape'); st.wait_for_timeout(200)
    rec('a box left in a closed window does not block Esc for other windows', st.evaluate("() => !document.getElementById('tEscProbe').classList.contains('active')")
        and st.locator('.ast-vid-ov').count() == 0)
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)   # a pop-out page opens its window on load
    rec('alert window is back for the rest of the test', st.locator('#win-alerts.active').count() == 1 and st.locator('[data-conn-howto=streamlabs]').is_visible())
    # v3.154: no written steps any more (the owner: the clip shows it); open-page button, paste button and token box at once
    rec('no written steps; open-page button, paste button, token box', st.locator('#astConn-streamlabs ol.ast-steps').count() == 0
        and st.locator('[data-conn-link=streamlabs]').count() == 1 and st.locator('[data-conn-paste=streamlabs]').count() == 1 and st.locator('[data-conn-key=streamlabs]').count() == 1
        and st.locator('[data-conn-open=streamlabs]').count() == 0)
    st.locator('[data-conn-go=streamlabs]').click(); st.wait_for_timeout(300)
    rec('connect with an empty box says to paste first', 'วาง token' in st.locator('[data-conn-msg=streamlabs]').text_content())
    st.locator('[data-conn-key=streamlabs]').fill('bad-token'); st.locator('[data-conn-go=streamlabs]').click(); st.wait_for_timeout(2000)
    rec('bad token -> error, still locked (%s)' % st.locator('[data-conn-msg=streamlabs]').text_content(), 'token' in st.locator('[data-conn-msg=streamlabs]').text_content() and all(c.is_disabled() for c in cbs()))
    # 📋 reads the copied token and connects in one press
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=BASE)
    st.evaluate("navigator.clipboard.writeText('good-token')")
    st.locator('[data-conn-paste=streamlabs]').click(); st.wait_for_timeout(4500)
    rec('good token -> connected, follow alerts unlocked + on', 'เชื่อมต่อ Streamlabs แล้ว' in st.locator('#astConn-streamlabs').text_content() and all((not c.is_disabled()) and c.is_checked() for c in cbs()))
    status = api('/api/streamlabs/status')
    rec('status never returns the token, socket connected %s' % status, 'good-token' not in json.dumps(status) and status['connected'] and status['state'] == 'connected')
    rec('token stored protected on disk', (Path(tmp) / 'streamlabs_alerts.dat').exists() and b'good-token' not in (Path(tmp) / 'streamlabs_alerts.dat').read_bytes())
    push({'type': 'follow', 'for': 'twitch_account', 'message': [{'name': 'TwFollower', '_id': 'f1'}]})
    ov.wait_for_timeout(2600)
    push({'type': 'follow', 'for': 'youtube_account', 'message': [{'name': 'YtSubscriber', '_id': 'f2'}]})
    ov.wait_for_timeout(2600)
    push({'type': 'follow', 'for': 'kick_account', 'message': [{'name': 'KickFollower', '_id': 'f3'}]})
    push({'type': 'follow', 'for': 'twitch_account', 'message': [{'name': 'TwFollower', '_id': 'f1'}]})          # duplicate
    push({'type': 'subscription', 'for': 'twitch_account', 'message': [{'name': 'SubViaSL', 'months': 3, '_id': 's1'}]})  # ignored: our reader has it
    push({'type': 'follow', 'for': 'kick_account', 'message': [{'name': 'Kevin', '_id': 'tst', 'isTest': True}]})
    ov.wait_for_timeout(2600)
    push({'type': 'follow', 'for': 'kick_account', 'message': [{'name': 'Kevin', '_id': 'tst', 'isTest': True}]})
    ov.wait_for_timeout(6000)
    al = [a['title'] for a in ov.evaluate('window.__alerts')]; print('   alerts', al)
    rec('follow alerts for Twitch, YouTube, Kick + each Streamlabs test press shows', al == ['TwFollower กดติดตามแล้ว', 'YtSubscriber กดติดตามแล้ว', 'KickFollower กดติดตามแล้ว', 'Kevin กดติดตามแล้ว', 'Kevin กดติดตามแล้ว'])
    m.wait_for_timeout(12000)
    roster = json.loads(urllib.request.urlopen(BASE + '/api/user-roster').read())['roster']
    got = {(e['platform'], e['username']): [x.get('event') for x in e.get('events', [])] for e in roster}
    print('   roster', got)
    rec('follows saved once in User Manager per platform, Streamlabs test follows not saved', got.get(('Twitch', 'TwFollower')) == ['follow'] and got.get(('Youtube', 'YtSubscriber')) == ['follow'] and got.get(('Kick', 'KickFollower')) == ['follow'] and ('Twitch', 'SubViaSL') not in got and ('Kick', 'Kevin') not in got)
    m.evaluate("window.openAuthorModal('TwFollower', 'Twitch', '', '', false)"); m.wait_for_timeout(1500)
    t = m.evaluate("(() => { const w = window._popoutWindows && window._popoutWindows['author-profile']; const d = (w && !w.closed) ? w.document : document; const p = d.getElementById('paneProfTab2'); return p ? p.innerText : ''; })()")
    print('   profile', t.replace('\n', ' | ')[:100]); rec('profile shows กดติดตาม', 'กดติดตาม' in t)
    st.screenshot(path=os.path.join(OUT, 'sl_connected.png'))
    st.locator('[data-conn-off=streamlabs]').click(); st.wait_for_timeout(1500)
    rec('disconnect -> locked again, token file removed', all(c.is_disabled() for c in cbs()) and not api('/api/streamlabs/status')['connected'] and not (Path(tmp) / 'streamlabs_alerts.dat').exists())
    # a token pasted into the box (Ctrl+V) connects by itself
    st.evaluate("navigator.clipboard.writeText('good-token')")
    st.locator('[data-conn-key=streamlabs]').click(); st.keyboard.press('Control+V'); st.wait_for_timeout(4500)
    rec('Ctrl+V into the box connects by itself', 'เชื่อมต่อ Streamlabs แล้ว' in st.locator('#astConn-streamlabs').text_content() and api('/api/streamlabs/status')['connected'])
    st.locator('[data-conn-off=streamlabs]').click(); st.wait_for_timeout(1500)
    rec('no login button any more, even when the app is registered: pasting the token is the one way', st.locator('[data-conn-login=streamlabs]').count() == 0 and st.locator('[data-conn-paste=streamlabs]').count() == 1)
    api('/api/streamlabs/login', {}); st.wait_for_timeout(7000)   # the backend login still works (no button for it now)
    print('   opened', OPENED[-1][:80] if OPENED else None)
    st_l = api('/api/streamlabs/status')
    rec('backend login (kept, no button): opens the Streamlabs authorize page and connects %s' % st_l, bool(OPENED) and OPENED[-1].startswith(_FB + '/authorize') and st_l['connected'])
    push({'type': 'follow', 'for': 'twitch_account', 'message': [{'name': 'AfterLogin', '_id': 'f9'}]}); ov.evaluate(COLLECT); ov.wait_for_timeout(2500)
    rec('follow arrives after login %s' % ov.evaluate('window.__alerts'), [x['title'] for x in ov.evaluate('window.__alerts')] == ['AfterLogin กดติดตามแล้ว'])
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
rec('real data untouched', REAL_DAT.exists() == real_dat_before and not _leaked())
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
