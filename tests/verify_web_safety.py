"""The app's own server and files: other web sites cannot read from it or command it, no file outside the app is served,
a layout file or voice model from someone else cannot run code, updates always check the site's certificate."""
import os; os.environ['BP3_TEST_ISOLATE'] = '1'
import http.client, inspect, json, pickle, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import launch_dev, updater
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
bad = []
def check(name, ok, info=''):
    print('PASS' if ok else 'FAIL', name, '' if ok else info, flush=True)
    if not ok: bad.append(name)
tmp = Path(tempfile.mkdtemp(prefix='bp3-safe-')); (tmp / 'secret.txt').write_text('only-a-test'); launch_dev.LAYOUT_FILE = str(tmp / 'l.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); P = srv.server_port; B = f'http://127.0.0.1:{P}'
def ask(path, h={}, m='GET', b=None):
    c = http.client.HTTPConnection('127.0.0.1', P, timeout=15); c.putrequest(m, path, skip_host='Host' in h)
    for k, v in h.items(): c.putheader(k, v)
    if b is not None: c.putheader('Content-Length', str(len(b)))
    c.endheaders(b); r = c.getresponse(); d = r.read(); return r.status, r.getheader('Access-Control-Allow-Origin'), d
drive = str(tmp / 'secret.txt').replace('\\', '/')
for path in ('/' + drive, '//' + drive, '/../AGENTS.md', '/assets/../../AGENTS.md', '/..\\AGENTS.md', '/%2e%2e/AGENTS.md', '/' + drive.replace(':', '%3a'), '/src/../AGENTS.md', '/file:///' + drive):
    s, _, d = ask(path); check('no file outside the app: ' + path[:3] + '...' + path[-12:], b'only-a-test' not in d and b'Protocol for' not in d, (s, d[:60]))
EVIL = {'Origin': 'https://evil.example'}; ev = json.dumps({'event': 'CHAT_CLEAR', 'payload': {}}).encode()
for path in ('/api/composer/layout', '/api/logs', '/api/user-roster', '/api/messages', '/index.html', '/api/version'):
    check('another site cannot read ' + path, ask(path, EVIL)[0] == 403 and ask(path, {'Host': f'evil.example:{P}'})[0] == 403 and ask(path, {'Origin': 'null'})[0] == 403)
for path in ('/api/overlay/events', '/api/shutdown', '/api/updater/apply', '/api/open-external', '/api/user-roster', '/api/composer/layout', '/api/platform/settings'):
    check('another site cannot send ' + path, ask(path, EVIL, 'POST', ev)[0] == 403)
X = {'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'no-cors', 'Sec-Fetch-Dest': 'image'}
check('nor through a picture or a link', ask('/api/open-external?url=x', X)[0] == 403 and ask('/api/open-external?url=x', {**X, 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'})[0] == 403)
check('nor show the app inside its own page', ask('/index.html', {**X, 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'iframe'})[0] == 403)
for host in ('127.0.0.1', 'localhost', '[::1]'):
    s, o, _ = ask('/api/composer/layout', {'Host': f'{host}:{P}', 'Origin': f'http://{host}:{P}'}); check('the app and OBS still can: ' + host, s == 200 and o == f'http://{host}:{P}', (s, o))
check('and without any browser header', ask('/api/version')[0] == 200 and ask('/overlay.html')[0] == 200 and ask('/api/overlay/events', {}, 'POST', ev)[0] == 200)
check('localhost page using 127.0.0.1 works', ask('/api/version', {**X, 'Referer': f'http://localhost:{P}/overlay.html'})[0] == 200)
src = inspect.getsource(updater); check('updates always check the certificate', '_create_unverified_context' not in src and 'CERT_NONE' not in src)
import urllib.request; opened = {m: updater._certifi_context().verify_mode for m in 'x'}; check('second certificate list checks too', opened['x'] == 2)
try:
    import torch
    class Bad:
        def __reduce__(self): return (os.mkdir, (str(tmp / 'pwned'),))
    torch.save({'weight': {}, 'x': Bad()}, str(tmp / 'bad.pth'), pickle_module=pickle); torch.save({'weight': {'enc_p.emb_phone.weight': torch.zeros(2, 256)}, 'config': [1]}, str(tmp / 'v1.pth'))
    from rvc_engine import RVCEngine
    import voice_downloader
    def load(f):
        e = RVCEngine(model_path=str(tmp / f))
        try: e.load()
        except Exception as x: return str(x)
        return ''
    r = load('bad.pth'); check('a voice model with code in it is refused and never runs', 'โค้ดแฝง' in r and not (tmp / 'pwned').exists(), r)
    check('a normal model file is still read', 'v1' in load('v1.pth'))
except ImportError: print('SKIP voice models: no torch')
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); pg = br.new_page(viewport={'width': 1920, 'height': 1080}); pg.goto(B + '/index.html?tool=composer'); pg.wait_for_function("window.ComposerStudio?.importProfile"); pg.wait_for_timeout(1500)
    H = '"><img src=x onerror="top.__pwned=1"><svg onload=top.__pwned=1>'
    types = pg.evaluate("()=>[...new Set([...document.querySelectorAll('[data-widget-type],[data-add-widget],[data-type]')].map(e=>e.dataset.widgetType||e.dataset.addWidget||e.dataset.type))]") or []
    types = sorted(set(types) | {'chat', 'text', 'clock', 'gacha', 'popup_info', 'event_list', 'goal', 'viewer', 'avatar', 'waveform', 'image', 'alerts', 'now_playing', 'speedrun', 'game_result', 'mask'})
    keys = ['title', 'text', 'fontFamily', 'fontColor', 'color', 'bg', 'label', 'name', 'goalTitle', 'currency', 'theme', 'style', 'url', 'src', 'gcSign', 'boxBg', 'strokeColor']
    lay = {'version': 3, 'activePageId': 'p', 'pages': [{'id': 'p', 'name': H, 'widgets': [{'id': 'w%d' % i, 'type': t, 'x': 10 * i, 'y': 40, 'width': 300, 'height': 200, **{k: H for k in keys}} for i, t in enumerate(types)]}]}
    pg.on('dialog', lambda d: d.accept()); pg.evaluate("(l)=>ComposerStudio.importProfile(JSON.stringify(l))", lay); pg.wait_for_timeout(2500)
    n = pg.evaluate("document.querySelectorAll('.composer-widget-badge').length"); check(f'a layout file full of code: {n} widgets open, nothing runs', n >= 8 and not pg.evaluate("window.__pwned===1||!!document.querySelector('[onerror*=pwned],[onload*=pwned]')"), n)
    evil = ThreadingHTTPServer(('127.0.0.1', 0), type('E', (launch_dev.SimpleHTTPRequestHandler,), {'do_GET': lambda s: (s.send_response(200), s.send_header('Content-Type', 'text/html'), s.end_headers(), s.wfile.write(b'<p>x')), 'log_message': lambda *a: None}))
    threading.Thread(target=evil.serve_forever, daemon=True).start()
    b2 = p.chromium.launch(channel='msedge', args=['--host-resolver-rules=MAP evil.example 127.0.0.1']); e = b2.new_page(); e.goto(f'http://evil.example:{evil.server_port}/')
    got = e.evaluate("(b)=>Promise.all([b+'/api/composer/layout',b+'/api/logs'].map(u=>fetch(u).then(r=>r.text(),()=>'blocked')))", B); check('a real browser on another site gets nothing', got == ['blocked', 'blocked'], got); b2.close(); br.close()
print('ALL PASS' if not bad else 'SOME FAILED'); sys.exit(bool(bad))
