"""Composer: right-click a widget on the canvas -> "ทำซ้ำไปหน้า <page>" for each other page (none when there is one page).
The copy keeps every setting, the same place and size, gets its own id, goes on top there (a MASK goes to the bottom
layer), the original stays as it was and the Composer stays on the page the owner is on.
usage: python tests/verify_composer_dup_to_page.py"""
import json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-dup2page-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
TXT = {'id': 'txt', 'type': 'text', 'title': 'ป้ายประกาศ', 'x': 120, 'y': 300, 'width': 640, 'height': 120, 'z': 2,
       'text': 'สวัสดีครับ', 'textColor': '#ff00aa', 'fontSize': 44, 'nested': {'a': [1, 2, {'b': 'c'}]}}
MASK = {'id': 'msk', 'type': 'mask', 'title': 'MASK', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'z': 1,
        'maskStyle': 'neonsign', 'maskSide': 'left', 'maskA1': '#123456'}
LAYOUT = {'activePageId': 'p1', 'pages': [
    {'id': 'p1', 'name': 'หน้าเล่นเกม', 'widgets': [MASK, TXT]},
    {'id': 'p2', 'name': 'พักจอ', 'widgets': [{'id': 'o1', 'type': 'clock', 'x': 0, 'y': 0, 'width': 300, 'height': 100, 'z': 1},
                                               {'id': 'o2', 'type': 'clock', 'x': 0, 'y': 200, 'width': 300, 'height': 100, 'z': 4}]},
    {'id': 'p3', 'name': 'จบสตรีม', 'widgets': []}]}
launch_dev.save_layout(json.loads(json.dumps(LAYOUT)))
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def lay():
    return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
def page(name):
    return next(p for p in lay()['pages'] if p['name'] == name)
MENU = """(id)=>{const row=[...document.querySelectorAll('.composer-ctx-widget-row')].find(r=>r.dataset.widgetId===id);
  return row?[...row.querySelectorAll('[data-action="dup-page"]')].map(a=>[a.dataset.pageId,a.textContent.trim()]):null}"""
CLICK = """([id,pid])=>{const row=[...document.querySelectorAll('.composer-ctx-widget-row')].find(r=>r.dataset.widgetId===id);
  const a=row&&row.querySelector('[data-action="dup-page"][data-page-id="'+pid+'"]');if(!a)return false;a.click();return true}"""
def right_click(cp, wid):
    box = cp.evaluate(f"(()=>{{const r=document.getElementById('widget-{wid}').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()")
    cp.mouse.click(box[0], box[1], button='right'); cp.wait_for_timeout(400)
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1600, 'height': 950})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_function("window.ComposerStudio && document.getElementById('widget-txt')", timeout=20000); cp.wait_for_timeout(1000)
    right_click(cp, 'txt')
    m = cp.evaluate(MENU, 'txt')
    check('right-click: one "ทำซ้ำไปหน้า" line for each other page, not this one', m == [['p2', '📄 ทำซ้ำไปหน้า พักจอ'], ['p3', '📄 ทำซ้ำไปหน้า จบสตรีม']], str(m))
    check('clicked "ทำซ้ำไปหน้า พักจอ"', cp.evaluate(CLICK, ['txt', 'p2'])); cp.wait_for_timeout(900)
    p1, p2 = page('หน้าเล่นเกม'), page('พักจอ')
    cp_ = [w for w in p2['widgets'] if w['type'] == 'text']
    orig = next(w for w in p1['widgets'] if w['id'] == 'txt')
    check('the original stays on its page, unchanged', {k: orig.get(k) for k in TXT} == TXT, str(orig))
    ok = len(cp_) == 1 and cp_[0]['id'] != 'txt' and all(cp_[0].get(k) == v for k, v in TXT.items() if k not in ('id', 'z'))
    check('the copy on พักจอ: every setting, same place and size, its own id', ok, str(cp_))
    check('the copy goes on top there', ok and cp_[0]['z'] > max(w.get('z', 0) for w in p2['widgets'] if w['type'] != 'text'), str([w.get('z') for w in p2['widgets']]))
    check('the other widgets there are untouched', [w['id'] for w in p2['widgets'] if w['type'] == 'clock'] == ['o1', 'o2'] and [w['z'] for w in p2['widgets'] if w['type'] == 'clock'] == [1, 4])
    check('the Composer stays on the page the owner is on', cp.evaluate("!!document.getElementById('widget-txt') && !document.getElementById('widget-o1')"))
    # a second copy to the same page is another widget again
    right_click(cp, 'txt'); cp.evaluate(CLICK, ['txt', 'p2']); cp.wait_for_timeout(900)
    t2 = [w for w in page('พักจอ')['widgets'] if w['type'] == 'text']
    check('copying again adds a second copy with a different id', len(t2) == 2 and t2[0]['id'] != t2[1]['id'], str([w['id'] for w in t2]))
    # MASK: copied with its look, and it stays the bottom layer on the page it goes to
    cp.evaluate("ComposerStudio.switchPage('p1')"); cp.wait_for_timeout(300)
    right_click(cp, 'txt')   # the MASK covers the whole canvas: it is in the list at any point
    m = cp.evaluate(MENU, 'msk')
    check('MASK row has the page lines too', m and len(m) == 2, str(m))
    cp.evaluate(CLICK, ['msk', 'p2']); cp.wait_for_timeout(900)
    p2 = page('พักจอ'); mk = [w for w in p2['widgets'] if w['type'] == 'mask']
    check('MASK copy keeps its style, side and colour', len(mk) == 1 and mk[0]['maskStyle'] == 'neonsign' and mk[0]['maskSide'] == 'left' and mk[0]['maskA1'] == '#123456' and mk[0].get('isFullScreen'), str(mk))
    check('MASK copy is the bottom layer there', mk and mk[0]['z'] < min(w.get('z', 0) for w in p2['widgets'] if w['type'] != 'mask'), str([(w['type'], w.get('z')) for w in p2['widgets']]))
    # the layer panel: right-click a layer row gives the same menu, for that one widget
    cp.click('body', position={'x': 5, 'y': 5}); cp.wait_for_timeout(200)
    cp.click('#composerLayersList .composer-layer-item[data-id="txt"]', button='right'); cp.wait_for_timeout(400)
    rows = cp.evaluate("[...document.querySelectorAll('#composerContextMenu .composer-ctx-widget-row')].map(r=>r.dataset.widgetId)")
    m = cp.evaluate(MENU, 'txt')
    check('layer panel right-click: the menu for that layer only, with a "ทำซ้ำไปหน้า" line for each other page', rows == ['txt'] and m and len(m) == 2, f'{rows} {m}')
    # owner (full-screen Composer): near the right edge the menu and its side menu stay inside the window, the side menu opens to the left
    box = cp.locator('#composerLayersList .composer-layer-item[data-id="txt"]').bounding_box()
    cp.mouse.click(box['x'] + box['width'] - 8, box['y'] + 10, button='right'); cp.wait_for_timeout(400)
    cp.hover('#composerContextMenu .composer-ctx-widget-row[data-widget-id="txt"]'); cp.wait_for_timeout(300)
    fit = cp.evaluate("(()=>{const m=document.getElementById('composerContextMenu').getBoundingClientRect(),f=document.querySelector('#composerContextMenu .composer-ctx-flyout-menu'),r=f.getBoundingClientRect();return {vw:innerWidth,vh:innerHeight,m:[m.left,m.right],f:[r.left,r.right,r.top,r.bottom],flip:f.classList.contains('flip'),wrap:[...f.querySelectorAll('.composer-ctx-action')].some(b=>b.getBoundingClientRect().height>40)}})()")
    check('layer panel at the right edge: the menu and its side menu stay inside the window, the side menu opens to the left, no wrapped lines',
          fit['m'][0] >= 0 and fit['m'][1] <= fit['vw'] and fit['f'][0] >= 0 and fit['f'][1] <= fit['vw'] and fit['f'][3] <= fit['vh'] and fit['flip'] and not fit['wrap'], str(fit))
    # owner: right-click one layer then others: only one menu stays; a left-click on a layer row closes it
    for _ in range(3):
        cp.mouse.click(box['x'] + box['width'] - 8, box['y'] + 10, button='right'); cp.wait_for_timeout(150)
    n1 = cp.evaluate("document.querySelectorAll('.composer-context-menu').length")
    cp.mouse.click(box['x'] + box['width'] - 8, box['y'] + 10); cp.wait_for_timeout(200)
    n2 = cp.evaluate("document.querySelectorAll('.composer-context-menu').length")
    cp.mouse.click(box['x'] + box['width'] - 8, box['y'] + 10, button='right'); cp.wait_for_timeout(150)
    cp.keyboard.press('Escape'); cp.wait_for_timeout(150)
    n3 = cp.evaluate("document.querySelectorAll('.composer-context-menu').length")
    check('right-clicking layer after layer keeps one menu; clicking a layer row or Esc closes it', n1 == 1 and n2 == 0 and n3 == 0, f'{n1} {n2} {n3}')
    cp.mouse.click(box['x'] + box['width'] - 8, box['y'] + 10, button='right'); cp.wait_for_timeout(300)
    cp.evaluate(CLICK, ['txt', 'p3']); cp.wait_for_timeout(900)
    p3 = [pg for pg in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'] if pg['id'] == 'p3'][0]
    t3 = [w for w in p3['widgets'] if w['type'] == 'text']
    check('layer panel: duplicate to the third page copies it there, same place', len(t3) == 1 and t3[0]['x'] == TXT['x'] and t3[0]['y'] == TXT['y'] and t3[0]['text'] == TXT['text'], str(t3))
    # one page only: no page lines
    one = json.loads(json.dumps(LAYOUT)); one['pages'] = one['pages'][:1]
    launch_dev._LAYOUT_CACHE = None; launch_dev.save_layout(one)
    cp.reload(); cp.wait_for_function("window.ComposerStudio && document.getElementById('widget-txt')", timeout=20000); cp.wait_for_timeout(1000)
    right_click(cp, 'txt')
    m = cp.evaluate(MENU, 'txt')
    check('with one page there are no "ทำซ้ำไปหน้า" lines; the plain duplicate is still there', m == [] and cp.evaluate("!!document.querySelector('.composer-ctx-widget-row [data-action=\"duplicate\"]')"), str(m))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
