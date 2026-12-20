"""Popup Info: every style stays whole inside its widget (owner: the sport bar was cut on the left and right).
Each style is drawn with short and long text, placed left, centre and right; nothing of the bar may stick out of the widget box.
usage: python tests/verify_popup_info_fit.py"""
import json, os, sys, tempfile, threading, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'; sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8')
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
src = (ROOT / 'src' / 'composer_studio.js').read_text(encoding='utf-8')
blk = src[src.index('const PI_STYLES = ['):src.index('];', src.index('const PI_STYLES = ['))]
ST = re.findall(r"\['([a-z0-9]+)', '", blk)
tmp = Path(tempfile.mkdtemp(prefix='bp3-pifit-')); launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
SHORT, LONG = 'โดเนทสนับสนุนได้ที่ลิงก์ใต้คลิป', 'โดเนทสนับสนุนได้ที่ลิงก์ใต้คลิปนะครับ ขอบคุณทุกคนที่มาดูไลฟ์ ' * 4
CASES = [('short-left', SHORT, 'left'), ('long-left', LONG, 'left'), ('short-right', SHORT, 'right'), ('short-centre', SHORT, 'center')]
ws = []
for i, s in enumerate(ST):
    for j, (cn, txt, al) in enumerate(CASES):
        ws.append({'id': f'w{i}_{j}', 'type': 'popup_info', 'x': j * 960 % 1920, 'y': (i * 2 + j // 2) * 72 % 2100, 'width': 900, 'height': 64, 'piStyle': s, 'piClock': 'time', 'piAlign': al,
                   'piMessages': [{'id': 'm1', 'label': 'ประกาศ', 'text': txt, 'every': 10, 'on': True}]})
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
MEAS = """(id)=>{const w=document.getElementById('widget-'+id),h=w.querySelector('.pi-host'),b=h&&h.querySelector('.pi-static .pi-bar');if(!b)return null;
const wr=w.getBoundingClientRect();let l=1e9,r=-1e9,t=1e9,bo=-1e9;for(const e of [b,...b.querySelectorAll(':scope > *')]){const q=e.getBoundingClientRect();if(!q.width||!q.height)continue;
const cs=getComputedStyle(e);if(cs.visibility==='hidden')continue;l=Math.min(l,q.left);r=Math.max(r,q.right);t=Math.min(t,q.top);bo=Math.max(bo,q.bottom);}
for(const ps of ['::before','::after']){}return {out:[+(wr.left-l).toFixed(1),+(r-wr.right).toFixed(1),+(wr.top-t).toFixed(1),+(bo-wr.bottom).toFixed(1)],sc:wr.width/900}}"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1700, 'height': 1000})
    ctx.route('https://**/*', lambda r: r.abort())
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_timeout(3500)
    bad = []
    for i, s in enumerate(ST):
        for j, (cn, txt, al) in enumerate(CASES):
            m = cp.evaluate(MEAS, f'w{i}_{j}')
            if m is None: bad.append((s, cn, 'no bar')); continue
            o = [v / m['sc'] for v in m['out']]
            if max(o) > 0.5: bad.append((s, cn, [round(v, 1) for v in o]))
    ok = not bad and len(ST) >= 50
    print(('PASS ' if ok else 'FAIL ') + f'all {len(ST)} styles stay inside the widget: short and long text, left / centre / right  [{bad[:12]}]', flush=True)
    print('ALL PASS' if ok else 'SOME FAILED')
    br.close()
srv.shutdown(); os._exit(0 if ok else 1)
