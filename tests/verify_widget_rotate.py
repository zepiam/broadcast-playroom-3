"""Widget rotation in the Composer (owner, Canva-like): a round rotate handle under the selected widget (above it when the
widget sits near the bottom of the canvas), drag to turn with a light pull to 0/45/90°, Shift = 15° steps, double-click to
straighten, saved as w.rotate; the OBS page shows the same turn; a turned widget resizes along its own sides with the
opposite side staying put; locked and full-screen widgets have no handle.
usage: python tests/verify_widget_rotate.py"""
import json, math, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-rotate-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
T = lambda i, **k: {'id': i, 'type': 'text', 'text': 'หมุนได้', 'width': 400, 'height': 120, **k}
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [
    T('a', x=700, y=200, z=3), T('b', x=300, y=930, z=2), T('c', x=1300, y=200, z=1, locked=True)]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
lw = lambda i: [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == i][0]
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1700, 'height': 1000})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_timeout(3000)
    HB = "id=>{const h=document.querySelector('#widget-'+id+' .composer-rotate-handle');if(!h)return null;const r=h.getBoundingClientRect(),w=document.getElementById('widget-'+id).getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2,s:r.width,vis:getComputedStyle(h).display!=='none',below:r.top>w.bottom,above:r.bottom<w.top,cx:w.left+w.width/2,cy:w.top+w.height/2}}"
    cp.evaluate("ComposerStudio.selectWidget('a')"); cp.wait_for_timeout(400)
    ha = cp.evaluate(HB, 'a')
    check('selected widget: a round rotate handle under it, big enough to click', ha and ha['vis'] and ha['below'] and ha['s'] >= 10, str(ha))
    cp.evaluate("ComposerStudio.selectWidget('b')"); cp.wait_for_timeout(400)
    hb = cp.evaluate(HB, 'b')
    check('widget near the bottom of the canvas: the handle sits above it', hb and hb['vis'] and hb['above'], str(hb))
    cp.evaluate("ComposerStudio.selectWidget('c')"); cp.wait_for_timeout(400)
    hc = cp.evaluate(HB, 'c')
    check('locked widget: no rotate handle shown', hc is None or not hc['vis'], str(hc))
    # drag a quarter turn: from below the centre to the left of it = +90° (clockwise on screen)
    cp.evaluate("ComposerStudio.selectWidget('a')"); cp.wait_for_timeout(400)
    h = cp.evaluate(HB, 'a'); R = h['y'] - h['cy']
    cp.mouse.move(h['x'], h['y']); cp.mouse.down()
    for k in range(1, 11):
        a = math.radians(90 + 89 * k / 10)   # ends at 179° from the +x axis = 89° turned, pulled to 90
        cp.mouse.move(h['cx'] + R * math.cos(a), h['cy'] + R * math.sin(a)); cp.wait_for_timeout(20)
    tip = cp.evaluate("(document.querySelector('.composer-rot-tip')||{}).textContent")
    cp.mouse.up(); cp.wait_for_timeout(2600)
    tr = cp.evaluate("document.getElementById('widget-a').style.transform")
    check('dragging the handle turns the widget; the angle shows while turning; 89° is pulled to 90° and saved', lw('a').get('rotate') == 90 and tr == 'rotate(90deg)' and tip == '90°', f"{lw('a').get('rotate')} {tr} {tip}")
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.composer-widget[data-id=\"a\"]')", timeout=15000); o.wait_for_timeout(800)
    ot = o.evaluate("[document.querySelector('.composer-widget[data-id=\"a\"]').style.transform, document.querySelector('.composer-widget[data-id=\"b\"]').style.transform, getComputedStyle(document.querySelector('.composer-widget[data-id=\"a\"]')).transformOrigin]")
    check('the OBS page shows the same turn about the centre; an unturned widget stays straight', ot[0] == 'rotate(90deg)' and ot[1] == '' and ot[2] == '200px 60px', str(ot))
    # Shift: 15° steps
    h = cp.evaluate(HB, 'a'); R = math.hypot(h['x'] - h['cx'], h['y'] - h['cy']); a0 = math.atan2(h['y'] - h['cy'], h['x'] - h['cx'])
    cp.mouse.move(h['x'], h['y']); cp.mouse.down(); cp.keyboard.down('Shift')
    for k in range(1, 6):
        a = a0 + math.radians(-37 * k / 5); cp.mouse.move(h['cx'] + R * math.cos(a), h['cy'] + R * math.sin(a)); cp.wait_for_timeout(20)
    cp.mouse.up(); cp.keyboard.up('Shift'); cp.wait_for_timeout(2600)
    check('holding Shift turns in 15° steps', lw('a').get('rotate') == 60, str(lw('a').get('rotate')))
    # resize a turned widget: drag its east handle; the west side stays where it is on screen
    cp.evaluate("(()=>{const w=ComposerStudio.getActivePage().widgets.find(x=>x.id==='a');w.rotate=90;ComposerStudio.selectWidget('a')})()"); cp.evaluate("document.getElementById('widget-a').style.transform='rotate(90deg)'"); cp.wait_for_timeout(300)
    P = "s=>{const r=document.querySelector(s).getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]}"
    w0 = cp.evaluate(P, '#widget-a .handle-w'); e0 = cp.evaluate(P, '#widget-a .handle-e')
    cp.mouse.move(*e0); cp.mouse.down(); cp.mouse.move(e0[0], e0[1] + 40, steps=6); cp.mouse.up(); cp.wait_for_timeout(2600)
    w1 = cp.evaluate(P, '#widget-a .handle-w'); s = lw('a')
    check('a turned widget resizes along its own side (down the screen = wider when turned 90°), the opposite side stays put',
          s['width'] > 440 and abs(s['height'] - 120) < 2 and abs(w1[0] - w0[0]) < 2 and abs(w1[1] - w0[1]) < 2, f"{s['width']}x{s['height']} {w0} {w1}")
    # double-click: straight again
    h = cp.evaluate(HB, 'a'); cp.mouse.dblclick(h['x'], h['y']); cp.wait_for_timeout(2600)
    check('double-clicking the handle straightens it; nothing left in the layout', 'rotate' not in lw('a') and cp.evaluate("document.getElementById('widget-a').style.transform") == '', str(lw('a').get('rotate')))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
print('ALL PASS' if all(res) else 'SOME FAILED')
srv.shutdown(); os._exit(0 if all(res) else 1)
