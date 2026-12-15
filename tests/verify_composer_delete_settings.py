"""Composer: when a widget is deleted, its settings on the left go with it (every widget type).
Also: deleting a different widget keeps the open settings; switching page closes settings of a widget not on that page.
usage: python tests/verify_composer_delete_settings.py"""
import json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-delset-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
TYPES = ['popup_info', 'event_list', 'goal_bar', 'mask', 'text', 'clock', 'viewer', 'image']
widgets = [{'id': f'w{i}', 'type': t, 'x': 40 + (i % 4) * 300, 'y': 40 + (i // 4) * 300, 'width': 260, 'height': 120} for i, t in enumerate(TYPES)]
widgets += [{'id': 'keep1', 'type': 'text', 'x': 1300, 'y': 40, 'width': 300, 'height': 100}, {'id': 'keep2', 'type': 'clock', 'x': 1300, 'y': 300, 'width': 300, 'height': 100}]
widgets += [{'id': 'lock1', 'type': 'text', 'x': 1300, 'y': 600, 'width': 300, 'height': 100, 'locked': True}]
launch_dev.save_layout({'activePageId': 'p1', 'pages': [{'id': 'p1', 'name': 'one', 'widgets': widgets},
                                                         {'id': 'p2', 'name': 'two', 'widgets': [{'id': 'other', 'type': 'text', 'x': 0, 'y': 0, 'width': 300, 'height': 100}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
PANEL = """(()=>{const l=document.getElementById('composerSidebarLeft'),b=document.getElementById('composerCustomizerBody'),e=document.getElementById('btnExpandCustPanel');
  return {open:!l.classList.contains('collapsed'),id:b.dataset.widgetId||'',filled:b.children.length>0,expand:e.classList.contains('visible')}})()"""
def ids(page=0):
    lay = json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())
    return [w['id'] for w in lay['pages'][page]['widgets']]
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1600, 'height': 950})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_function("window.ComposerStudio && document.getElementById('widget-w0')", timeout=20000); cp.wait_for_timeout(1000)
    # the owner's way: settings open, the widget selected, Delete key
    cp.evaluate("ComposerStudio.openWidgetSettings('w0')"); cp.wait_for_timeout(500)
    st = cp.evaluate(PANEL)
    check('Popup Info settings open first', st['open'] and st['id'] == 'w0' and st['filled'], str(st))
    cp.evaluate("document.activeElement && document.activeElement.blur()"); cp.keyboard.press('Delete'); cp.wait_for_timeout(700)
    st = cp.evaluate(PANEL)
    check('Delete key: Popup Info gone and its settings closed and emptied', not st['open'] and not st['filled'] and st['id'] == '' and not st['expand'] and not cp.query_selector('#piMsgList'), str(st))
    check('Delete key: Popup Info removed from the layout', 'w0' not in ids())
    # every other widget type, deleted through the Composer's delete
    for i, t in enumerate(TYPES[1:], 1):
        cp.evaluate(f"ComposerStudio.openWidgetSettings('w{i}')"); cp.wait_for_timeout(350)
        before = cp.evaluate(PANEL)
        cp.evaluate(f"ComposerStudio.deleteWidget('w{i}')"); cp.wait_for_timeout(350)
        st = cp.evaluate(PANEL)
        check(f'{t}: settings were open, deleted -> settings closed', before['open'] and before['id'] == f'w{i}' and not st['open'] and not st['filled'], f'{before} -> {st}')
    # a locked widget cannot be deleted, whichever way the owner tries; unlocked it deletes as usual
    TOAST = "(()=>{const t=document.getElementById('toast')||document.querySelector('.toast');return t?t.textContent:''})()"
    cp.evaluate("ComposerStudio.selectWidget('lock1')"); cp.wait_for_timeout(300)
    cp.evaluate("document.activeElement && document.activeElement.blur()"); cp.keyboard.press('Delete'); cp.wait_for_timeout(500)
    by_key = 'lock1' in ids() and cp.evaluate("!!document.getElementById('widget-lock1')")
    toast = cp.evaluate(TOAST) + app.evaluate(TOAST)
    cp.evaluate("document.querySelector('#composerLayersList [data-id=\"lock1\"] [data-action=\"delete\"]').click()"); cp.wait_for_timeout(500)
    by_bin = 'lock1' in ids()
    binbtn = cp.evaluate("(()=>{const b=document.querySelector('#composerLayersList [data-id=\"lock1\"] [data-action=\"delete\"]');return [b.getAttribute('aria-disabled'),b.title]})()")
    box = cp.evaluate("(()=>{const r=document.getElementById('widget-lock1').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()")
    cp.mouse.click(box[0], box[1], button='right'); cp.wait_for_timeout(400)
    ctxdel = cp.evaluate("(()=>{const row=[...document.querySelectorAll('.composer-ctx-widget-row')].find(r=>r.dataset.widgetId==='lock1');const d=row&&row.querySelector('[data-action=\"delete\"]');if(!d)return null;const st=d.getAttribute('aria-disabled');d.click();return st})()")
    cp.wait_for_timeout(500)
    by_menu = 'lock1' in ids()
    cp.evaluate("ComposerStudio.deleteWidget('lock1')"); cp.wait_for_timeout(500)
    by_call = 'lock1' in ids()
    check('locked widget: Delete key, layer bin, right-click menu and delete all leave it in place (%s)' % [by_key, by_bin, by_menu, by_call], by_key and by_bin and by_menu and by_call)
    check('locked widget: the bin and the menu item look disabled, the bin says to unlock first (%s %s)' % (binbtn, ctxdel), binbtn[0] == 'true' and 'ปลดล็อค' in binbtn[1] and ctxdel == 'true')   # toasts are switched off in the app (owner's choice), so the disabled look and its tooltip are the cue
    cp.evaluate("document.querySelector('#composerLayersList [data-id=\"lock1\"] [data-action=\"toggle-lock\"]').click()"); cp.wait_for_timeout(400)
    cp.evaluate("document.querySelector('#composerLayersList [data-id=\"lock1\"] [data-action=\"delete\"]').click()"); cp.wait_for_timeout(1500)
    check('unlocked: the layer bin deletes it as before', 'lock1' not in ids())
    # deleting another widget keeps the open settings
    cp.evaluate("ComposerStudio.openWidgetSettings('keep1')"); cp.wait_for_timeout(350)
    cp.evaluate("ComposerStudio.deleteWidget('keep2')"); cp.wait_for_timeout(350)
    st = cp.evaluate(PANEL)
    check('deleting a different widget keeps the open settings', st['open'] and st['id'] == 'keep1' and st['filled'], str(st))
    # page switch: settings of a widget on the old page close
    cp.evaluate("ComposerStudio.switchPage('p2')"); cp.wait_for_timeout(500)
    st = cp.evaluate(PANEL)
    check('switching page closes settings of a widget not on that page', not st['open'] and not st['filled'], str(st))
    cp.evaluate("ComposerStudio.openWidgetSettings('other')"); cp.wait_for_timeout(350)
    st = cp.evaluate(PANEL)
    check('settings still open normally afterwards', st['open'] and st['id'] == 'other' and st['filled'], str(st))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
