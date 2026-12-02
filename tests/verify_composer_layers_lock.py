"""Composer (popped out): a locked widget can't be clicked on the canvas, clicks go through to the widget underneath
(at the click position), and it can still be picked from the layer list. The layer list has a drag bar to make it
taller or shorter (remembered; double-click resets).
usage: python tests/verify_composer_layers_lock.py"""
import os, sys, tempfile, threading
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-layerlock-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
widgets = [{'id': 'under', 'type': 'text', 'x': 300, 'y': 300, 'width': 500, 'height': 150, 'z': 1, 'textMode': 'static', 'text': 'ข้างล่าง', 'title': 'ข้างล่าง'},
           {'id': 'top', 'type': 'text', 'x': 100, 'y': 100, 'width': 1400, 'height': 800, 'z': 5, 'textMode': 'static', 'text': 'ข้างบน', 'title': 'ข้างบน', 'bgEnabled': False}]
widgets += [{'id': f'x{i}', 'type': 'text', 'x': 1600, 'y': 40 + i * 40, 'width': 200, 'height': 30, 'z': 2, 'textMode': 'static', 'text': f'x{i}', 'title': f'x{i}'} for i in range(8)]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': widgets}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
SEL = "ComposerStudio.getState().selectedWidgetId"
def center(pg, wid, dx=0.5, dy=0.5):
    bb = pg.locator(f'#widget-{wid}').bounding_box(); return bb['x'] + bb['width'] * dx, bb['y'] + bb['height'] * dy
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1500, 'height': 1000}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    page = ctx.new_page(); page.goto(B + '/index.html'); page.wait_for_function("typeof openToolWindow==='function'"); page.wait_for_timeout(1200)
    def open_composer():
        with page.expect_popup() as info: page.evaluate("openToolWindow('composer')")
        c = info.value; c.wait_for_load_state('domcontentloaded'); c.set_viewport_size({'width': 1500, 'height': 1000}); c.wait_for_timeout(2500); return c
    c = open_composer()
    x, y = center(c, 'under')
    c.mouse.click(x, y); c.wait_for_timeout(400)
    check('unlocked: a click on the overlap picks the widget on top', c.evaluate(SEL) == 'top', str(c.evaluate(SEL)))
    c.locator('.composer-layer-item', has_text='ข้างบน').locator('[data-action="toggle-lock"]').click(); c.wait_for_timeout(600)
    check('the top widget is locked', c.evaluate("ComposerStudio.getActivePage().widgets.find(w=>w.id==='top').locked===true"))
    c.evaluate("ComposerStudio.getState().selectedWidgetId=null")
    x, y = center(c, 'under')
    c.mouse.click(x, y); c.wait_for_timeout(400)
    check('locked: the same click goes through to the widget underneath', c.evaluate(SEL) == 'under', str(c.evaluate(SEL)))
    tx, ty = center(c, 'top', 0.85, 0.85)
    c.mouse.click(tx, ty); c.wait_for_timeout(400)
    check('locked: a click where nothing else is selects nothing', c.evaluate(SEL) in (None, ''), str(c.evaluate(SEL)))
    before = c.evaluate("ComposerStudio.getActivePage().widgets.find(w=>w.id==='top').x")
    c.mouse.move(tx, ty); c.mouse.down(); c.mouse.move(tx + 120, ty + 60, steps=6); c.mouse.up(); c.wait_for_timeout(400)
    check('locked: dragging on it does not move it', c.evaluate("ComposerStudio.getActivePage().widgets.find(w=>w.id==='top').x") == before)
    c.locator('.composer-layer-item', has_text='ข้างบน').locator('.composer-layer-name, span').first.click(); c.wait_for_timeout(400)
    check('a locked widget can still be picked from the layer list', c.evaluate(SEL) == 'top', str(c.evaluate(SEL)))
    # layer list height
    lst = c.locator('#composerLayersList'); grip = c.locator('#composerLayersResizer')
    check('a drag bar sits under the layer list', grip.count() == 1)
    h0 = lst.bounding_box()['height']; g = grip.bounding_box()
    c.mouse.move(g['x'] + g['width'] / 2, g['y'] + g['height'] / 2); c.mouse.down(); c.mouse.move(g['x'] + g['width'] / 2, g['y'] + 180, steps=8); c.mouse.up(); c.wait_for_timeout(300)
    h1 = lst.bounding_box()['height']
    check('dragging it down makes the list taller', h1 > h0 + 120, f'{h0:.0f} -> {h1:.0f}')
    g = grip.bounding_box()
    c.mouse.move(g['x'] + g['width'] / 2, g['y'] + g['height'] / 2); c.mouse.down(); c.mouse.move(g['x'] + g['width'] / 2, g['y'] - 120, steps=8); c.mouse.up(); c.wait_for_timeout(300)
    h2 = lst.bounding_box()['height']
    check('dragging it up makes it shorter', h2 < h1 - 80, f'{h1:.0f} -> {h2:.0f}')
    c.close(); page.wait_for_timeout(800)
    c = open_composer()
    h3 = c.locator('#composerLayersList').bounding_box()['height']
    check('the height is remembered when the Composer opens again', abs(h3 - h2) < 3, f'{h2:.0f} / {h3:.0f}')
    c.locator('#composerLayersResizer').dblclick(); c.wait_for_timeout(300)
    check('double-click on the bar resets the height', c.evaluate("document.getElementById('composerLayersList').style.height") == '' and c.evaluate("localStorage.getItem('bp3_composer_layers_h')") is None)
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
