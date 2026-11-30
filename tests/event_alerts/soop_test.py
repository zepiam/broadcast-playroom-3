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
import chat_soop
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
# frames exactly as captured on a live SOOP channel (2026-11-30), nickname changed
F0018 = ['\x1b\t001800000123', 'qn308dud', 'epaldks114', 'ผู้ส่งบอลลูน', '5', '17316', '0', '7789', '1', '0', '0', 'yumi', 'a882c4fe-9fb7-426f-93d8-73a6af4ea34e', 'ko_KR']
F0087 = ['\x1b\t008700000456', '7789', 'qn308dud', 'kdd999888777', 'สายแอด', 'แอดบอลลูน 20 ลูก', 'ส่งแอดบอลลูนแล้ว', '[campaign]', 'https://x/icon.png', 'https://x/pc_0.png', '20', '0', '0', '0']
F0004 = ['\x1b\t000400000789', '1', 'qn308dud', 'qn308dud', '65540|33554432', 'psk542', 'x', '65536|163840']
F0005 = ['\x1b\t000500000100', 'สวัสดีครับ', 'chatter1', '0', '0', '0', 'คนแชท', '0']
cfg = api('/api/event-alerts/config')
for k, a in cfg['alerts'].items(): a['duration'] = 2
cfg['global']['gap'] = 0
api('/api/event-alerts/config', cfg)
rec('SOOP balloon + ad balloon are in the alert settings (default image default.gif)', cfg['alerts']['soop:balloon']['mediaUrl'].endswith('default.gif') and 'soop:adballoon' in cfg['alerts'])
chat_bridge.clear_messages()
soop = chat_soop.SoopChat(on_message=lambda m: chat_bridge._on_message('soop', m))
COLLECT = """() => { window.__alerts = []; const seen = new WeakSet(); if (window.__eaObs) window.__eaObs.disconnect();
  (window.__eaObs = new MutationObserver(() => { document.querySelectorAll('.bp3ea-box').forEach(b => { if (seen.has(b)) return; seen.add(b); const c = b.querySelector('.bp3ea-card');
    window.__alerts.push({ title: c.querySelector('.bp3ea-title').textContent, img: (c.querySelector('.bp3ea-media img') || {}).src || '' }); }); })
  ).observe(document.body, { childList: true, subtree: true }); }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    m = ctx.new_page(); m.on('pageerror', lambda e: errs.append('main: ' + str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000)
    ov = ctx.new_page(); ov.on('pageerror', lambda e: errs.append('ov: ' + str(e)[:150])); ov.goto(BASE + '/?p=1'); ov.wait_for_timeout(3500); ov.evaluate(COLLECT)
    for fr in (F0004, F0005, F0018, F0087):
        soop._handle_raw('\x0c'.join(fr).encode('utf-8'))
    ov.wait_for_timeout(7000)
    al = ov.evaluate('window.__alerts'); print('   alerts', al)
    rec('balloon alert "ผู้ส่งบอลลูน ส่งบอลลูน 5 ลูก" with default.gif', any(a['title'] == 'ผู้ส่งบอลลูน ส่งบอลลูน 5 ลูก' and a['img'].endswith('default.gif') for a in al))
    rec('ad balloon alert "สายแอด ส่งแอดบอลลูน 20 ลูก"', any(a['title'] == 'สายแอด ส่งแอดบอลลูน 20 ลูก' for a in al))
    rec('join list frame and chat line make no alert', len(al) == 2)
    rows = m.evaluate("Array.from(document.querySelectorAll('#chatList .chat-row')).map(r => r.innerText.replace(/\\s+/g, ' ').trim())")
    print('   rows', rows)
    rec('live chat rows: chat line + 2 balloon rows', any('สวัสดีครับ' in r for r in rows) and any('ผู้ส่งบอลลูน ส่งบอลลูน 5 ลูก' in r for r in rows) and any('สายแอด ส่งแอดบอลลูน 20 ลูก' in r for r in rows))
    m.wait_for_timeout(12000)
    roster = json.loads(urllib.request.urlopen(BASE + '/api/user-roster').read())['roster']
    ev = {e['username']: [(x.get('event'), x.get('amount')) for x in e.get('events', [])] for e in roster}
    print('   roster', {k: v for k, v in ev.items() if v})
    rec('User Manager saves the balloons', ev.get('ผู้ส่งบอลลูน') == [('balloon', 5)] and ev.get('สายแอด') == [('adballoon', 20)])
    m.evaluate("window.openAuthorModal('ผู้ส่งบอลลูน', 'Soop', '', '', false)"); m.wait_for_timeout(1500)
    t = m.evaluate("(() => { const w = window._popoutWindows && window._popoutWindows['author-profile']; const d = (w && !w.closed) ? w.document : document; const p = d.getElementById('paneProfTab2'); return p ? p.innerText : ''; })()")
    print('   profile', t.replace('\n', ' | ')[:100]); rec('profile shows ส่งบอลลูน 5 ลูก', 'ส่งบอลลูน' in t and '5 ลูก' in t)
    st = ctx.new_page(); st.on('pageerror', lambda e: errs.append('alerts: ' + str(e)[:150])); st.goto(BASE + '/index.html?popout=alerts'); st.wait_for_timeout(3500)
    rec('settings list has a SOOP group with บอลลูน and แอดบอลลูน', st.locator('.ast-plat', has_text='SOOP').count() == 1 and st.locator('.ast-item[data-key="soop:balloon"]').count() == 1 and st.locator('.ast-item[data-key="soop:adballoon"]').count() == 1)
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
rec('no test viewer leaked into the real viewer list %s' % _leaked(), not _leaked())
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
