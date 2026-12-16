"""Relay page: every field, button and dropdown stays inside its platform box at every app text size (normal, large,
xlarge) and window width. Owner saw the eye button stick out of the box on 2026-12-16 (large text, wide window).
usage: BP3_TEST_ISOLATE=1 python tests/verify_relay_fit.py <screenshot folder>"""
import sys, os, threading, tempfile
from pathlib import Path
ROOT=str(Path(__file__).resolve().parents[1]); OUT=Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE']='1'; os.environ['BP3_DEV_SERVE_SRC']='1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp=Path(tempfile.mkdtemp()); launch_dev.LAYOUT_FILE=str(tmp/'layout.json'); launch_dev._LAYOUT_CACHE=None
launch_dev.relay.set_enabled(True)
launch_dev.relay.save_settings({'targets': {'mylive': {'key': 'abcd1234'}}})
srv=ThreadingHTTPServer(('127.0.0.1',0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever,daemon=True).start()
JS="""(()=>{const bad=[];document.querySelectorAll('.rl-target').forEach(c=>{const r=c.getBoundingClientRect();c.querySelectorAll('*').forEach(e=>{const q=e.getBoundingClientRect();if(!q.width)return;if(q.right>r.right+0.5||q.left<r.left-0.5)bad.push(c.dataset.id+':'+(e.className||e.tagName)+':'+Math.round(q.right-r.right))})});
 const g=document.getElementById('rlTargets').getBoundingClientRect();const outGrid=Array.from(document.querySelectorAll('.rl-target')).filter(c=>c.getBoundingClientRect().right>g.right+0.5).length;
 return {bad:[...new Set(bad)].slice(0,8),n:bad.length,outGrid,cols:getComputedStyle(document.getElementById('rlTargets')).gridTemplateColumns.split(' ').length}})()"""
fails=0
with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge')
    for size in ('normal','large','xlarge'):          # one context per text size, resized per width (low memory)
        ctx=b.new_context(viewport={'width':1400,'height':900})
        ctx.add_init_script(f"localStorage.setItem('bp3_ui_text_size','{size}')")
        ctx.route('https://**/*', lambda r: r.abort())
        pg=ctx.new_page(); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?popout=relay'); pg.wait_for_timeout(3000)
        for w in (420, 520, 700, 880, 1100, 1400):
            pg.set_viewport_size({'width':w,'height':900}); pg.wait_for_timeout(500)
            r=pg.evaluate(JS); ok=r['n']==0 and r['outGrid']==0 and r['cols']>=2; fails+=not ok
            print(('PASS' if ok else 'FAIL'), size, w, r, flush=True)
            if (size, w) in (('large',1100),('xlarge',880),('normal',880),('xlarge',420),('large',520)):
                el=pg.locator('#rlTargets'); el.scroll_into_view_if_needed(); el.screenshot(path=str(OUT/f'targets_{size}_{w}.png'))
        ctx.close()
    b.close()
srv.shutdown(); launch_dev.relay.shutdown()
print('ALL PASS' if not fails else f'{fails} FAILED', flush=True); os._exit(0 if not fails else 1)
