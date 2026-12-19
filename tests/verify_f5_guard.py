"""Owner 2026-12-19: a stray F5 must not reload the program. Only Ctrl+R / Ctrl+Shift+R / Ctrl+F5 reload.
Serves the built dist/ pages (build first). For every program window page:
  - F5 and Shift+F5 are cancelled by the page (defaultPrevented, which Edge checks before reloading), headless and in an Edge window,
  - a key listener on the page still receives F5 (key-binding boxes can still record it),
  - Ctrl+R and Ctrl+F5 reload.
OBS pages (overlay.html) are left alone: F5 still reloads there.
usage: BP3_TEST_ISOLATE=1 python tests/verify_f5_guard.py"""
import sys, os, threading, tempfile
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1]); sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
results = []
def check(name, ok, info=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info else ''), flush=True)

tmp = Path(tempfile.mkdtemp()); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_address[1]}'
PAGES = ['/index.html', '/index.html?popout=settings', '/composer.html', '/input_layout_editor.html',
         '/discord_voice_style.html', '/voice_save.html', '/dock.html']
MARK = """(()=>{window.__bp3mark=1;window.__keys=[];document.addEventListener('keydown',e=>{if(e.key==='F5')window.__keys.push([e.shiftKey,e.defaultPrevented])});})()"""

def run(headless, label):
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge', headless=headless); ctx = b.new_context(viewport={'width': 1200, 'height': 850})
        ctx.route('https://**/*', lambda r: r.abort())
        pg = ctx.new_page()
        # does this browser really reload on F5? (OBS page has no guard)
        pg.goto(B + '/overlay.html'); pg.wait_for_timeout(1200); pg.evaluate(MARK)
        pg.keyboard.press('F5'); pg.wait_for_timeout(1800)
        native = pg.evaluate("window.__bp3mark") is None
        print(f'INFO {label}: Playwright key press triggers the browser reload itself: {native}')
        for path in PAGES:
            pg.goto(B + path); pg.wait_for_timeout(2500); pg.evaluate(MARK)
            pg.mouse.click(5, 300)
            pg.keyboard.press('F5'); pg.wait_for_timeout(1200)
            pg.keyboard.press('Shift+F5'); pg.wait_for_timeout(1200)
            stayed = pg.evaluate("window.__bp3mark") == 1
            keys = pg.evaluate("window.__keys") if stayed else None
            check(f'{label} {path}: F5 and Shift+F5 do not reload, listeners still see F5', stayed and keys == [[False, True], [True, True]], str(keys))
            if True:
                for combo in ('Control+r', 'Control+F5'):
                    pg.evaluate(MARK)
                    try:
                        with pg.expect_navigation(timeout=8000): pg.keyboard.press(combo)
                        pg.wait_for_timeout(1500); ok = pg.evaluate("window.__bp3mark") is None
                    except Exception as e: ok = False
                    check(f'{label} {path}: {combo} reloads', ok)
        b.close()
    return True

run(True, 'headless')
run(False, 'Edge window')


# Real Windows key presses into the window could not be sent from the test machine (focus rules), so the check is
# that the page cancels F5 (what Edge looks at before it reloads).
srv.shutdown()
print('ALL PASS' if all(results) else 'SOME FAILED')
sys.exit(0 if all(results) else 1)
