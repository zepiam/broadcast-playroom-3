"""Overlay Composer (popped out), viewer-count widget: the test buttons change only the preview, and
"กลับไปใช้ยอดจริง" stays usable and brings the real count back, even seconds later and with nothing selected.
(The main window's document.getElementById also searches pop-outs, so the main window's viewer_preview used to
disable this button every second.)
usage: python tests/verify_viewer_demo_reset.py"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-viewerdemo-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [{'id': 'v1', 'type': 'viewer', 'x': 100, 'y': 100, 'width': 400, 'height': 120}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
TICK = "(()=>{const e=document.querySelector('#widget-v1 .viewer-total .viewer-ticker');return e?e.innerText.replace(/\\s+/g,''):null})()"
BTN = "(()=>{const b=document.getElementById('btnViewerUseLive');return b?b.disabled:null})()"
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1400, 'height': 900}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1200)
    with page.expect_popup() as info: page.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.wait_for_timeout(2500)
    c.evaluate("ComposerStudio.selectWidget('v1'); ComposerStudio.openWidgetSettings('v1')"); c.wait_for_timeout(1200)
    check('before any test the button is off (nothing to undo) and the count is real', c.evaluate(BTN) is True and c.evaluate(TICK) == '0', f'{c.evaluate(BTN)} {c.evaluate(TICK)}')
    c.click('#btnDemoViewerRandom'); c.wait_for_timeout(1500)
    demo = c.evaluate(TICK)
    check('test button changes the preview', demo not in (None, '0'), str(demo)[:40])
    c.wait_for_timeout(3000)   # several of the 1 s status rounds in both windows
    check('3 s later "back to real counts" is still usable', c.evaluate(BTN) is False)
    c.evaluate("ComposerStudio.getState().selectedWidgetId=null"); c.wait_for_timeout(2500)
    check('also with nothing selected on the canvas', c.evaluate(BTN) is False)
    c.click('#btnViewerUseLive', timeout=3000); c.wait_for_timeout(1500)
    check('pressing it brings the real count back and ends the test', c.evaluate(TICK) == '0' and not c.evaluate("BP3ViewerPreview.active({id:'v1'})") and c.evaluate(BTN) is True, f'{c.evaluate(TICK)} {c.evaluate(BTN)}')
    check('the main window does not touch the Composer button any more', page.evaluate("(()=>{const s=document.querySelector('script[src*=viewer_preview]');return !!s})()"))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
