"""Turned widgets and the canvas edges (owner: a Donate Goal turned upright could not touch the edge, and near the edge it
could not be turned back).
- the rotate button's icon sits square in its circle;
- a widget turned 90° drags flush to the left / top / right / bottom edge by what is seen (its frame may go past the edge);
- arrow keys keep it flush; snapping uses what is seen;
- the rotate button stays on the canvas next to an edge, so it can be grabbed; turning back to level slides the widget in
  just enough to stay on the canvas;
- the OBS page puts it in the same place.
usage: python tests/verify_rotate_edges.py"""
import json, math, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-rotedge-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [
    {'id': 'g', 'type': 'goal_bar', 'x': 700, 'y': 450, 'width': 600, 'height': 80, 'rotate': 90, 'goalKind': 'donate', 'goalTarget': 1000, 'goalBase': {}},
    {'id': 't', 'type': 'text', 'text': 'ตรง', 'x': 100, 'y': 100, 'width': 300, 'height': 100}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
lw = lambda i: [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == i][0]
BOX = """id=>{const st=document.getElementById('composerCanvasStage').getBoundingClientRect(),r=document.getElementById('widget-'+id).getBoundingClientRect(),k=st.width/1920;
  const h=document.querySelector('#widget-'+id+' .composer-rotate-handle'),hr=h?h.getBoundingClientRect():null;
  return {l:(r.left-st.left)/k,t:(r.top-st.top)/k,r:(r.right-st.left)/k,b:(r.bottom-st.top)/k,cx:r.left+r.width/2,cy:r.top+r.height/2,k,
    h:hr?{x:hr.left+hr.width/2,y:hr.top+hr.height/2,in:hr.left>=st.left&&hr.right<=st.right&&hr.top>=st.top&&hr.bottom<=st.bottom,vis:getComputedStyle(h).display!=='none'}:null}}"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1700, 'height': 1000})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_timeout(3000)
    cp.evaluate("ComposerStudio.selectWidget('t')"); cp.wait_for_timeout(300)
    ic = cp.evaluate("""(()=>{const h=document.querySelector('#widget-t .composer-rotate-handle'),s=h.querySelector('svg').getBoundingClientRect(),r=h.getBoundingClientRect();
      return [Math.abs((s.left+s.width/2)-(r.left+r.width/2)),Math.abs((s.top+s.height/2)-(r.top+r.height/2)),r.width]})()""")
    check('rotate button: the icon sits in the middle of its circle', ic[0] < 0.6 and ic[1] < 0.6, str(ic))
    sym = cp.evaluate("document.querySelector('#widget-t .composer-rotate-handle svg').getAttribute('stroke')")
    check('rotate button: the new two-arrow icon', sym == 'currentColor')

    def drag_to(dx, dy):
        b = cp.evaluate(BOX, 'g'); cp.mouse.move(b['cx'], b['cy']); cp.mouse.down()
        cp.mouse.move(b['cx'] + dx / 2, b['cy'] + dy / 2, steps=5); cp.mouse.move(b['cx'] + dx, b['cy'] + dy, steps=5); cp.mouse.up(); cp.wait_for_timeout(500)
        return cp.evaluate(BOX, 'g')
    cp.evaluate("ComposerStudio.selectWidget('g')"); cp.wait_for_timeout(300)
    b = drag_to(-2500, 0)
    check('turned 90°: drags flush to the left edge by what is seen', abs(b['l']) < 1.5, f"seen left {b['l']:.1f}")
    cp.wait_for_timeout(2300)
    check('its frame may go past the edge: x saved as -260', lw('g')['x'] == -260, str(lw('g')['x']))
    b = drag_to(0, -2500)
    check('flush to the top edge', abs(b['t']) < 1.5, f"{b['t']:.1f}")
    b = drag_to(4000, 0)
    check('flush to the right edge', abs(b['r'] - 1920) < 1.5, f"{b['r']:.1f}")
    b = drag_to(0, 4000)
    check('flush to the bottom edge', abs(b['b'] - 1080) < 1.5, f"{b['b']:.1f}")
    b = drag_to(-4000, 0); cp.wait_for_timeout(300)
    cp.evaluate("document.getElementById('widget-g').focus?.()")
    cp.keyboard.press('ArrowLeft'); cp.wait_for_timeout(300)
    b = cp.evaluate(BOX, 'g')
    check('arrow key at the edge keeps it flush', abs(b['l']) < 1.5, f"{b['l']:.1f}")
    check('next to the left edge the rotate button is still on the canvas', b['h'] and b['h']['vis'] and b['h']['in'], str(b['h']))
    cp.wait_for_timeout(2300)
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.composer-widget[data-id=\"g\"]')", timeout=15000); o.wait_for_timeout(800)
    ob = o.evaluate("(()=>{const e=document.querySelector('.composer-widget[data-id=\"g\"]');return [e.style.left,e.style.transform,Math.round(e.getBoundingClientRect().left)]})()")
    check('OBS page: same place, the seen edge on the screen edge', ob[0] == f"{lw('g')['x']}px" and ob[1] == 'rotate(90deg)' and abs(ob[2]) <= 1, str(ob))
    # turn it back to level right there
    h = b['h']; R = math.hypot(h['x'] - b['cx'], h['y'] - b['cy']); a0 = math.atan2(h['y'] - b['cy'], h['x'] - b['cx'])
    cp.mouse.move(h['x'], h['y']); cp.mouse.down()
    for k in range(1, 13):
        a = a0 - math.radians(90 * k / 12); cp.mouse.move(b['cx'] + R * math.cos(a), b['cy'] + R * math.sin(a)); cp.wait_for_timeout(20)
    cp.mouse.up(); cp.wait_for_timeout(2600)
    s = lw('g'); b2 = cp.evaluate(BOX, 'g')
    check('next to the edge it turns back to level', 'rotate' not in s, str(s.get('rotate')))
    check('turned back, it slides in just enough to stay on the canvas', s['x'] == 0 and abs(b2['l']) < 1.5, f"x={s['x']} seen={b2['l']:.1f}")
    # snapping: a level widget's edge lines up with a turned widget's seen edge
    cp.evaluate("(()=>{const w=ComposerStudio.getActivePage().widgets.find(x=>x.id==='g');w.rotate=90;w.x=700;w.y=100;ComposerStudio.selectWidget('g')})()"); cp.wait_for_timeout(200)
    cp.evaluate("ComposerStudio.selectWidget('t')"); cp.wait_for_timeout(300)
    seen_left = 700 + 300 - 40   # turned upright: 80 wide, centred on x 1000
    bt = cp.evaluate(BOX, 't'); want = seen_left - 300   # t's right edge on g's seen left edge
    cp.mouse.move(bt['cx'], bt['cy']); cp.mouse.down(); cp.mouse.move(bt['cx'] + (want - 100 + 5) * bt['k'], bt['cy'], steps=8); cp.mouse.up(); cp.wait_for_timeout(2600)
    check('snapping lines up with what is seen of a turned widget', lw('t')['x'] == want, f"{lw('t')['x']} vs {want}")
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
print('ALL PASS' if all(res) else 'SOME FAILED')
srv.shutdown(); os._exit(0 if all(res) else 1)
