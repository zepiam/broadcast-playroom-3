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
for f, ctype in [('follow.gif', 'image/gif'), ('sub.gif', 'image/gif'), ('bits.gif', 'image/gif'), ('donate.gif', 'image/gif'), ('raid.gif', 'image/gif'), ('default.gif', 'image/gif'), ('alert.mp3', 'audio/mpeg')]:
    r = urllib.request.urlopen(BASE + '/assets/alerts/' + f)
    rec('served %s %s %d bytes' % (f, r.headers.get('Content-Type'), len(r.read())), r.status == 200 and ctype in (r.headers.get('Content-Type') or ''))
    rec('in dist: %s' % f, (Path(ROOT) / 'dist' / 'assets' / 'alerts' / f).exists())
cfg = api('/api/event-alerts/config')
want = {'twitch:follow': 'follow.gif', 'kick:follow': 'follow.gif', 'youtube:follow': 'follow.gif', 'twitch:sub': 'sub.gif', 'youtube:sub': 'sub.gif',
        'kick:giftsub': 'sub.gif', 'youtube:giftsub': 'sub.gif', 'twitch:bits': 'bits.gif', 'kick:bits': 'bits.gif', 'youtube:superchat': 'donate.gif',
        'easydonate:donation': 'donate.gif', 'twitch:raid': 'raid.gif'}
rec('default image per event', all(cfg['alerts'][k]['mediaUrl'] == '/assets/alerts/' + v for k, v in want.items()))
rec('default sound alert.mp3 for every event', all(a['soundUrl'] == '/assets/alerts/alert.mp3' for a in cfg['alerts'].values()))
for k, a in cfg['alerts'].items(): a['duration'] = 2
cfg['global']['gap'] = 0
cfg['alerts']['twitch:bits']['mediaUrl'] = ''          # user cleared the image
api('/api/event-alerts/config', cfg)
rec('a cleared image stays cleared after saving', api('/api/event-alerts/config')['alerts']['twitch:bits']['mediaUrl'] == '')
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge', args=['--autoplay-policy=no-user-gesture-required']); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}; window.__sounds=[]; const _A=window.Audio; window.Audio=function(u){window.__sounds.push(String(u)); return new _A(u);};")
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(3500)
    ov.evaluate("""() => { window.__imgs = []; new MutationObserver(() => document.querySelectorAll('.bp3ea-card').forEach(c => { if (c.__seen) return; c.__seen = 1; const i = c.querySelector('.bp3ea-media img'); window.__imgs.push(i ? i.getAttribute('src') : 'icon'); })).observe(document.body, { childList: true, subtree: true }); }""")
    for k in ('twitch:follow', 'youtube:sub', 'twitch:bits', 'youtube:superchat', 'twitch:raid'):
        ov.evaluate(f"window.BP3EventAlert.test('{k}')"); ov.wait_for_timeout(2700)
    imgs = ov.evaluate('window.__imgs'); snds = ov.evaluate('window.__sounds')
    print('   images', imgs); print('   sounds', snds)
    rec('overlay shows follow/sub/donate/raid gifs, cleared bits shows the icon', imgs == ['/assets/alerts/follow.gif', '/assets/alerts/sub.gif', 'icon', '/assets/alerts/donate.gif', '/assets/alerts/raid.gif'])
    rec('alert.mp3 plays for each alert', len(snds) == 5 and all(s.endswith('/assets/alerts/alert.mp3') for s in snds))
    ok_img = ov.evaluate("(async () => { const i = new Image(); i.src = '/assets/alerts/sub.gif'; await i.decode(); return i.naturalWidth > 0; })()")
    rec('gif decodes in the browser', ok_img)
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.set_viewport_size({'width': 1360, 'height': 860})
    st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    rec('settings preview shows the default gif', st.locator('.ast-media-prev img').get_attribute('src') == '/assets/alerts/sub.gif' and 'alert.mp3' in st.locator('#astSettings').text_content())
    st.screenshot(path=os.path.join(OUT, 'alert_defaults.png'))
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
