"""Live events panel (กิจกรรมสด) remembers being hidden (after v3.138):
- hidden with the top-bar button: still hidden after the app restarts, button not lit
- shown again: still shown after a restart
- hidden with the panel's own X: also remembered
- a first start (nothing saved) shows it as before
usage: python tests/verify_events_panel_memory.py"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-evp-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': []}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
ST = "(()=>{const c=document.getElementById('eventsCol'),b=document.getElementById('btnEventsToggle');return [c.classList.contains('collapsed'),b.classList.contains('active'),c.getBoundingClientRect().width]})()"
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1500, 'height': 950})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page()
    def start():
        app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(2500)
        return app.evaluate(ST)
    s0 = start()
    check('first start: the panel shows, its button lit', s0[0] is False and s0[1] is True, str(s0))
    app.evaluate("document.getElementById('btnEventsToggle').click()"); app.wait_for_timeout(600)
    s1 = start()
    check('hidden with the top-bar button: still hidden after a restart, button not lit', s1[0] is True and s1[1] is False, str(s1))
    app.evaluate("document.getElementById('btnEventsToggle').click()"); app.wait_for_timeout(600)
    s2 = start()
    check('shown again: still shown after a restart', s2[0] is False and s2[1] is True, str(s2))
    app.evaluate("document.querySelector('#eventsCol .btn-close-events').click()"); app.wait_for_timeout(600)
    s3 = start()
    check('hidden with the panel\'s own X: also remembered', s3[0] is True and s3[1] is False, str(s3))
    br.close()
check('no page errors', not errors, str(errors[:3]))
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED', f'({sum(res)}/{len(res)})')
sys.exit(0 if all(res) else 1)
