"""The far-left Relay On badge (owner 2026-12-16): a rectangle, and 'Relay On', the rate and 'Mbps' stay inside it
at app text 100%, 120% and 140%, for rates 8.0, 45 and 123, and for the warn and down labels."""
import sys, os, json, threading, tempfile
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]); sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'; os.environ['BP3_DEV_SERVE_SRC'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp()); OUT.mkdir(parents=True, exist_ok=True)
results = []
def check(name, ok, info=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info != '' else ''), flush=True)
tmp = Path(tempfile.mkdtemp()); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
state = {'rate': 8.0e6, 'level': 'ok'}
def compact(route):
    route.fulfill(status=200, content_type='application/json', body=json.dumps({'enabled': True, 'level': state['level'], 'live': 2, 'targets': 2,
        'out_bitrate': state['rate'], 'live_since': 1, 'obs_in': True, 'targets_state': {}}))
JS = """(()=>{const b=document.getElementById('btnRailRelay');const r=b.getBoundingClientRect();const out=[];
 b.querySelectorAll('.relay-rail-title,.relay-rail-rate,.relay-rail-unit').forEach(e=>{const q=e.getBoundingClientRect();
 if(q.left<r.left+1.5||q.right>r.right-1.5||q.top<r.top+1.5||q.bottom>r.bottom-1.5||e.scrollWidth>e.clientWidth+1)out.push(e.className+':'+Math.round(q.left-r.left)+'/'+Math.round(r.right-q.right))});
 return {on:b.classList.contains('relay-on'),out,radius:parseFloat(getComputedStyle(b).borderTopLeftRadius),w:Math.round(r.width),h:Math.round(r.height),
  text:b.querySelector('.relay-rail-live').innerText.replace(/\\n/g,' ')}})()"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    for size in ('normal', 'large', 'xlarge'):
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        ctx.add_init_script(f"localStorage.setItem('bp3_ui_text_size','{size}')")
        ctx.route('https://**/*', lambda r: r.abort()); ctx.route('**/api/relay/compact*', compact)
        pg = ctx.new_page(); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html'); pg.wait_for_timeout(4000)
        for rate, level in ((8.0e6, 'ok'), (45e6, 'ok'), (123e6, 'ok'), (8.0e6, 'warn'), (8.0e6, 'down')):
            state.update(rate=rate, level=level); pg.wait_for_timeout(1800)
            r = pg.evaluate(JS)
            check(f'{size} {level} {rate/1e6:g} Mbps: rectangle, text inside', r['on'] and not r['out'] and r['radius'] <= 6, r)
        pg.locator('#btnRailRelay').screenshot(path=str(OUT / f'rail_{size}.png'))
        ctx.close()
    b.close()
srv.shutdown(); launch_dev.relay.shutdown()
print('ALL PASS' if all(results) else f'{results.count(False)} FAILED', flush=True); os._exit(0 if all(results) else 1)
