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
chat_bridge.clear_messages(); n = [0]
def ev(plat, author, event, text='', **kw):
    n[0] += 1; extra = kw.pop('extra', {}); extra['source_id'] = 'um%d' % n[0]
    chat_bridge._on_message(plat, ChatMessage(platform=plat, author=author, text=text, event=event, extra=extra, **kw))
res = []
def rec(name, ok): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge'); ctx = b.new_context(viewport={'width': 1500, 'height': 900}); errs = []
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    m = ctx.new_page(); m.on('pageerror', lambda e: errs.append(str(e)[:150])); m.goto(BASE + '/index.html'); m.wait_for_timeout(5000)
    ev('twitch', 'GiftRecv', 'message', 'สวัสดีครับ'); m.wait_for_timeout(1500)
    ev('twitch', 'SubFan', 'resub', 'ขอบคุณครับ', extra={'detail': {'months': 6}})
    ev('twitch', 'BitsGuy', 'bits', 'Cheer500 เชียร์!', amount=500)
    ev('twitch', 'Raider', 'raid', amount=42, extra={'detail': {'viewers': 42}})
    for i in range(5): ev('twitch', 'BigGifter', 'subgift', '', extra={'detail': {'recipient': 'GiftRecv' if i == 0 else 'r%d' % i, 'count': 1}})
    ev('youtube', 'YtSuperFan', 'superchat', 'hi', amount=5, system_text='5 USD', extra={'detail': {'amount_display': '$5.00', 'currency': 'USD'}})
    ev('youtube', 'Member', 'membership', '', extra={'detail': {'months': 24}})
    ev('youtube', 'YtGifter', 'subgift', '', amount=10, extra={'detail': {'is_gifter': True, 'count': 10}})
    ev('youtube', 'YtLucky', 'subgift', '', extra={'detail': {'is_gifter': False, 'recipient': 'YtLucky'}})
    ev('kick', 'BigKick', 'bits', 'สู้ๆ', amount=100)
    ev('kick', 'KickGifter', 'subgift', '🎁 มอบ KICK Sub ×3', extra={'is_gifter': True, 'detail': {'is_gifter': True, 'count': 3, 'recipients': ['a', 'b', 'c'], 'gifter': 'KickGifter'}})
    ev('kick', 'KickLucky', 'subgift', '🎁 ได้รับ KICK Sub', extra={'is_gifter': False, 'detail': {'is_gifter': False, 'recipients': ['KickLucky'], 'gifter': 'KickGifter'}})
    m.wait_for_timeout(14000)
    roster = json.loads(urllib.request.urlopen(BASE + '/api/user-roster').read())['roster']
    E = {e['username']: e.get('events') or [] for e in roster}
    def one(u): return (E.get(u) or [{}])[-1]
    for u in ('SubFan', 'BitsGuy', 'Raider', 'BigGifter', 'GiftRecv', 'YtSuperFan', 'Member', 'YtGifter', 'YtLucky', 'BigKick', 'KickGifter', 'KickLucky'):
        print('   ', u, [{k: v for k, v in x.items() if k in ('event', 'amount', 'amountText', 'count', 'months', 'viewers', 'gifter', 'text')} for x in E.get(u, [])])
    rec('resub saved with months 6 + message', one('SubFan').get('months') == 6 and one('SubFan').get('text') == 'ขอบคุณครับ')
    rec('bits 500 saved', one('BitsGuy').get('amount') == 500)
    rec('raid viewers 42', one('Raider').get('viewers') == 42)
    rec('5 twitch gift notices -> ONE record count 5 with recipients', len(E.get('BigGifter', [])) == 1 and one('BigGifter').get('count') == 5 and len(one('BigGifter').get('recipients') or []) == 5)
    rec('known recipient gets received from BigGifter', any(x.get('event') == 'subgift_received' and x.get('gifter') == 'BigGifter' for x in E.get('GiftRecv', [])))
    rec('superchat keeps $5.00', one('YtSuperFan').get('amountText') == '$5.00')
    rec('member 24 months', one('Member').get('months') == 24)
    rec('youtube gifter count 10', one('YtGifter').get('event') == 'subgift' and one('YtGifter').get('count') == 10)
    rec('youtube recipient saved as received, not as gifter', one('YtLucky').get('event') == 'subgift_received')
    rec('kick gifter count 3, no system text', one('KickGifter').get('count') == 3 and one('KickGifter').get('text') == '')
    rec('kick recipient received from KickGifter', one('KickLucky').get('event') == 'subgift_received' and one('KickLucky').get('gifter') == 'KickGifter')
    def tab2(u, plat):
        m.evaluate(f"window.openAuthorModal({json.dumps(u)}, {json.dumps(plat)}, '', '', false)"); m.wait_for_timeout(1500)
        return m.evaluate("(() => { const w = window._popoutWindows && window._popoutWindows['author-profile']; const d = (w && !w.closed) ? w.document : document; const p = d.getElementById('paneProfTab2'); return p ? p.innerText : ''; })()")
    t = tab2('BigGifter', 'Twitch'); print('    UI BigGifter:', t.replace('\n', ' | ')[:140]); rec('profile shows 5 ซับ', '5 ซับ' in t)
    t = tab2('BigKick', 'Kick'); print('    UI BigKick:', t.replace('\n', ' | ')[:140]); rec('profile shows KICKs for Kick', '100 KICKs' in t and 'ส่ง KICKs' in t)
    t = tab2('YtSuperFan', 'YouTube'); print('    UI YTFan:', t.replace('\n', ' | ')[:140]); rec('profile shows $5.00', '$5.00' in t and '฿' not in t)
    t = tab2('SubFan', 'Twitch'); rec('profile shows ครบ 6 เดือน', 'ครบ 6 เดือน' in t)
    t = tab2('KickLucky', 'Kick'); print('    UI KickLucky:', t.replace('\n', ' | ')[:140]); rec('profile shows received from KickGifter', 'ได้รับซับของขวัญ' in t and 'จาก KickGifter' in t)
    rec('no page errors %s' % errs[:3], not errs)
    b.close()
rec('no test viewer leaked into the real viewer list %s' % _leaked(), not _leaked())
srv.shutdown(); print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0)
