"""A poll started from the Dock shows exactly the choices typed there, whatever tool windows are open.
Every tool window is a full page with its own hidden ASK form (4 sample choices); v3.178 and earlier added those
to the poll when Composer, Settings or another tool window was open. Also: saving a preset stores only its own choices.
usage: python tests/verify_ask_dock_choices.py"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
launch_dev.LAYOUT_FILE = str(Path(tempfile.mkdtemp(prefix='bp3-askdock-')) / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'P', 'widgets': [{'id': 'a1', 'type': 'ask', 'x': 100, 'y': 100, 'width': 700, 'height': 600}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
WANT = ['กินแล้ว', 'ยังไม่กิน']; SAMPLES = ('Valorant', 'ROV', 'Just Chatting', 'Minecraft')
with sync_playwright() as p:
    br = p.chromium.launch()
    for opened in ([], ['composer'], ['settings'], ['composer', 'settings'], ['ask'], ['ask', 'composer']):
        name = '+'.join(opened) or 'no window'
        ctx = br.new_context(viewport={'width': 1300, 'height': 820}); ctx.route('https://**/*', lambda r: r.abort())
        ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
        app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof startAskPoll==='function'"); app.wait_for_timeout(1000)
        for w in opened:
            with app.expect_popup() as info: app.evaluate(f"openToolWindow('{w}')")
            info.value.wait_for_load_state(); info.value.wait_for_timeout(900)
        obs = ctx.new_page(); obs.goto(B + '/?p=1')
        dock = ctx.new_page(); dock.goto(B + '/dock.html'); dock.wait_for_timeout(1200)
        dock.evaluate("sendAction('ask_start',{question:'กินข้าวยัง',choices:['กินแล้ว','ยังไม่กิน'],answer_mode:'numbers',duration_sec:120,no_limit:false,realtime:true})")
        app.wait_for_function("window._askPollState?.phase==='voting'", timeout=8000); obs.wait_for_timeout(1500)
        got = app.evaluate("_askPollState.choices.map(c=>c.text)")
        check(f'{name} open: the poll has the 2 typed choices', got == WANT, str(got))
        txt = ' '.join(f.evaluate("document.body?document.body.innerText:''") for f in obs.frames)
        check(f'{name} open: OBS shows them and no sample choices', all(w in txt for w in WANT) and not any(s in txt for s in SAMPLES), txt[:120].replace('\n', ' '))
        dk = dock.evaluate("document.getElementById('askLiveBox').innerText")
        check(f'{name} open: the Dock shows them and no sample choices', all(w in dk for w in WANT) and not any(s in dk for s in SAMPLES), dk[:120].replace('\n', ' '))
        cur = app.evaluate("askCurrentPoll().choices")
        check(f'{name} open: a preset saved now has only its own choices', cur == WANT, str(cur))
        ctx.close()
check('no page errors', not errors, str(errors[:3]))
print('ALL PASS' if all(res) else 'SOME FAILED', len(res), flush=True)
os._exit(0 if all(res) else 1)
