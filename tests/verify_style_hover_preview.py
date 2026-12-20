"""Composer style pickers: pointing at a style tile shows the widget on the canvas in that style at once; moving the
mouse off shows it as set again, with no click. The OBS page shows the same preview and goes back too; nothing is
saved, the editor's own layout read never sees the preview, and a preview left behind (Composer closed while
pointing) lapses by itself within a few seconds.
A click still picks the style (saved). Checked on MASK (both tabs), Goal, Popup Info, Game Result and Viewer.
usage: python tests/verify_style_hover_preview.py"""
import json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-hover-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
WID = [{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'z': 1, 'maskStyle': 'techwhite', 'maskBase': '#123456'},
       {'id': 'g', 'type': 'goal_bar', 'x': 100, 'y': 900, 'width': 700, 'height': 120, 'z': 2, 'goalStyle': 'neon'},
       {'id': 'pi', 'type': 'popup_info', 'x': 1000, 'y': 700, 'width': 600, 'height': 200, 'z': 3},
       {'id': 'gr', 'type': 'game_result', 'x': 1300, 'y': 100, 'width': 520, 'height': 300, 'z': 4, 'grStyle': 'glass'},
       {'id': 'vw', 'type': 'viewer', 'x': 100, 'y': 100, 'width': 240, 'height': 55, 'z': 5, 'viewerTheme': 'pill', 'viewer_theme': 'pill'}]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': WID}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def saved(i):
    return next(w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == i)
# the widget's drawing with attributes in a fixed order (redrawing in place may list them in another order)
HTML = """i=>{const e=document.getElementById('widget-'+i);if(!e)return '';const ser=n=>n.nodeType===3?n.data:n.nodeType!==1?'':'<'+n.tagName+[...n.attributes].map(a=>a.name+'='+(a.name==='class'?a.value.split(/\s+/).sort().join(' '):a.value)).sort().join(' ')+'>'+[...n.childNodes].map(ser).join('')+'</>';return ser(e)}"""
STATE = "i=>JSON.stringify(ComposerStudio.getActivePage().widgets.find(w=>w.id===i))"
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1700, 'height': 1000})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(800)
    obs0 = o.evaluate("document.querySelector('.mk-host').innerHTML.length")
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_function("window.ComposerStudio && document.getElementById('widget-k')", timeout=20000); cp.wait_for_timeout(1200)
    def tile_on(sel, grid=None):   # bring the tile's tab and page up, then point at it
        cp.evaluate("""s=>{const t=document.querySelector(s);if(t.dataset.mkGrp){const b=document.querySelector('[data-mk-stab="'+t.dataset.mkGrp+'"]');b.click();}
          const pg=t.dataset.mkPage??t.dataset.glPage??t.dataset.piPage??t.dataset.grPage;t.scrollIntoView({block:'center'});const pager=t.closest('.comp-card-body,.cwc-section-body,#composerCustomizerBody').querySelector('[data-mk-goto="'+pg+'"],[data-gl-goto="'+pg+'"],[data-pi-goto="'+pg+'"],[data-gr-goto="'+pg+'"]');if(pager)pager.click();}""", sel)
        cp.wait_for_timeout(250); cp.hover(sel); cp.wait_for_timeout(500)
    # MASK
    cp.evaluate("ComposerStudio.openWidgetSettings('k')"); cp.wait_for_timeout(900)
    h0, s0 = cp.evaluate(HTML, 'k'), cp.evaluate(STATE, 'k')
    tile_on('[data-mk-style="neonsign"]')
    h1 = cp.evaluate(HTML, 'k')
    check('MASK: pointing at ป้ายนีออนไฟตก redraws the canvas widget in that style at once', h1 != h0 and '#ff3fa4' in h1, h1[:60])
    check('while pointing: nothing saved, the widget settings in the editor unchanged',
          saved('k').get('maskStyle') == 'techwhite' and saved('k').get('maskBase') == '#123456' and cp.evaluate(STATE, 'k') == s0)
    try: o.wait_for_function("document.querySelector('.mk-host').innerHTML.includes('#ff3fa4')", timeout=3000); obs_on = True
    except Exception: obs_on = False
    check('while pointing: the OBS page shows the pointed style too (within a poll)', obs_on)
    pv = json.loads(urllib.request.urlopen(B + '/api/composer/layout?preview=1').read())['pages'][0]['widgets'][0].get('maskStyle')
    check("the editor's layout read never has the preview; the OBS read does", saved('k').get('maskStyle') == 'techwhite' and pv == 'neonsign', str(pv))
    cp.wait_for_timeout(3600)
    check('pointing longer than 3 s: the OBS preview is kept alive', '#ff3fa4' in o.evaluate("document.querySelector('.mk-host').innerHTML"))
    tile_on('[data-mk-style="marquee"]')
    h2 = cp.evaluate(HTML, 'k')
    check('moving to the next tile shows that one', h2 != h1 and h2 != h0 and '#ffd98a' in h2)
    cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    try: o.wait_for_function("n=>document.querySelector('.mk-host').innerHTML.length===n", arg=obs0, timeout=3000); obs_back = True
    except Exception: obs_back = False
    check('mouse off: the OBS page is back to the set style', obs_back and '#ffd98a' not in o.evaluate("document.querySelector('.mk-host').innerHTML"))
    hb = cp.evaluate(HTML, 'k')
    check('mouse off the tiles: the widget is back as set, no click needed', hb == h0 and cp.evaluate(STATE, 'k') == s0, f"{h0[:5]} {hb[:5]} {next((i for i,(x,y) in enumerate(zip(h0,hb)) if x!=y), None)} {h0[next((i for i,(x,y) in enumerate(zip(h0,hb)) if x!=y), 0):][:200]} ||| {hb[next((i for i,(x,y) in enumerate(zip(h0,hb)) if x!=y), 0):][:200]}")
    tile_on('[data-mk-style="pastel"]'); hp = cp.evaluate(HTML, 'k'); cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    check('a still style (แบบนิ่ง tab) previews and goes back too', hp != h0 and cp.evaluate(HTML, 'k') == h0)
    tile_on('[data-mk-style="ember"]'); cp.click('[data-mk-style="ember"]'); cp.wait_for_timeout(2800)
    check('a click still picks the style: saved and kept after the mouse leaves', saved('k').get('maskStyle') == 'ember')
    cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    check('after the click the canvas keeps the picked style', '#ff6a13' in cp.evaluate(HTML, 'k'))
    o.wait_for_timeout(3800)
    check('after the click the OBS page keeps the picked style once the preview lapses', '#ff6a13' in o.evaluate("document.querySelector('.mk-host').innerHTML"))
    # a preview left behind (Composer gone while pointing) lapses by itself
    o0 = o.evaluate("document.querySelector('.mk-host').innerHTML.length")
    lost = dict(saved('k')); lost['maskStyle'] = 'cctv'; lost.pop('maskBase', None)
    urllib.request.urlopen(urllib.request.Request(B + '/api/composer/preview', data=json.dumps({'widget': lost}).encode(), headers={'Content-Type': 'application/json'}))
    try: o.wait_for_function("document.querySelector('.mk-host').innerHTML.includes('#ff3b3b')", timeout=3000); shown = True
    except Exception: shown = False
    try: o.wait_for_function("n=>document.querySelector('.mk-host').innerHTML.length===n", arg=o0, timeout=6000); gone = True
    except Exception: gone = False
    check('a preview nobody renews disappears from the OBS page by itself within a few seconds', shown and gone and saved('k').get('maskStyle') == 'ember', f'{shown} {gone}')
    # the tiles vanish under a still mouse (panel redrawn): the preview stops and the OBS page goes back by itself
    tile_on('[data-mk-style="cctv"]')
    try: o.wait_for_function("document.querySelector('.mk-host').innerHTML.includes('#ff3b3b')", timeout=3000); on_obs = True
    except Exception: on_obs = False
    cp.evaluate("document.getElementById('mkStyleGrid').replaceChildren()")
    try: o.wait_for_function("document.querySelector('.mk-host').innerHTML.includes('#ff6a13') && !document.querySelector('.mk-host').innerHTML.includes('#ff3b3b')", timeout=4500); back = True
    except Exception: back = False
    check('if the pointed tile disappears (panel redrawn), the preview ends and the OBS page shows the set style again', on_obs and back and saved('k').get('maskStyle') == 'ember', f'{on_obs} {back}')
    cp.evaluate("ComposerStudio.openWidgetSettings('k')"); cp.wait_for_timeout(600)
    # Goal
    cp.evaluate("ComposerStudio.openWidgetSettings('g')"); cp.wait_for_timeout(900)
    cp.click('[data-gl-acc="style"]'); cp.wait_for_timeout(400)   # the style card starts folded
    g0, gs0 = cp.evaluate(HTML, 'g'), cp.evaluate(STATE, 'g')
    other = cp.evaluate("[...document.querySelectorAll('#glStyleGrid [data-gl-style]')].map(t=>t.dataset.glStyle).find(s=>s!=='neon')")
    tile_on(f'[data-gl-style="{other}"]')
    g1 = cp.evaluate(HTML, 'g')
    cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    check(f'Goal: pointing at {other} previews it, mouse off puts the set style back, nothing saved', g1 != g0 and cp.evaluate(HTML, 'g') == g0 and cp.evaluate(STATE, 'g') == gs0 and saved('g').get('goalStyle') == 'neon')
    # Popup Info
    cp.evaluate("ComposerStudio.openWidgetSettings('pi')"); cp.wait_for_timeout(900)
    p0, ps0 = cp.evaluate(HTML, 'pi'), cp.evaluate(STATE, 'pi')
    cur = json.loads(ps0).get('piStyle')
    other = cp.evaluate("c=>[...document.querySelectorAll('#piStyleGrid [data-pi-style]')].map(t=>t.dataset.piStyle).find(s=>s!==c)", cur)
    tile_on(f'[data-pi-style="{other}"]')
    p1 = cp.evaluate(HTML, 'pi')
    cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    check(f'Popup Info: pointing at {other} previews it, mouse off puts it back, nothing saved', p1 != p0 and cp.evaluate(HTML, 'pi') == p0 and cp.evaluate(STATE, 'pi') == ps0 and saved('pi').get('piStyle') == json.loads(ps0).get('piStyle'))
    GRB = "()=>{const b=document.querySelector('#widget-gr .gr-box');return b?b.className+'|'+b.innerHTML:''}"   # what is drawn (the host's cache attributes left out)
    def dbg_gr(r0, r1, rs0, gr_obs):
        now = cp.evaluate(GRB); k = next((i for i, (x, y) in enumerate(zip(r0, now)) if x != y), None)
        return f"{gr_obs} {'gr-s-neoncat' in r1} {now == r0} {cp.evaluate(STATE, 'gr') == rs0} diff@{k}: {r0[k or 0:][:160]} || {now[k or 0:][:160]}"
    # Game Result
    cp.evaluate("ComposerStudio.openWidgetSettings('gr')"); cp.wait_for_timeout(900)
    cp.click('[data-gr-acc="style"]'); cp.wait_for_timeout(400)   # the style card starts folded
    r0, rs0 = cp.evaluate(GRB), cp.evaluate(STATE, 'gr')
    tile_on('[data-gr-style="neoncat"]')
    r1 = cp.evaluate(GRB)
    try: o.wait_for_function("!!document.querySelector('.composer-widget[data-id=\"gr\"] .gr-s-neoncat')", timeout=3000); gr_obs = True
    except Exception: gr_obs = False
    cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    check('Game Result: pointing at a style tile previews it on the canvas and OBS, mouse off puts it back, nothing saved',
          'gr-s-neoncat' in r1 and 'gr-s-neoncat' not in r0 and gr_obs and cp.evaluate(GRB) == r0 and cp.evaluate(STATE, 'gr') == rs0 and saved('gr').get('grStyle') == 'glass', dbg_gr(r0, r1, rs0, gr_obs))
    tile_on('[data-gr-style="pixel"]'); cp.click('[data-gr-style="pixel"]'); cp.wait_for_timeout(2800); cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    check('Game Result: a click still picks the style', saved('gr').get('grStyle') == 'pixel' and 'gr-s-pixel' in cp.evaluate(HTML, 'gr'))
    # Viewer
    cp.evaluate("ComposerStudio.openWidgetSettings('vw')"); cp.wait_for_timeout(900)
    v0, vs0 = cp.evaluate(HTML, 'vw'), cp.evaluate(STATE, 'vw')
    tile_on('[data-vw-theme="neon"]')
    v1 = cp.evaluate(HTML, 'vw')
    try: o.wait_for_function("!!document.querySelector('.composer-widget[data-id=\"vw\"] .viewer-theme-neon, .composer-widget[data-id=\"vw\"].viewer-theme-neon')", timeout=3000); vw_obs = True
    except Exception: vw_obs = False
    cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    check('Viewer: pointing at a style tile previews it on the canvas and OBS, mouse off puts it back, nothing saved',
          'viewer-theme-neon' in v1 and 'viewer-theme-neon' not in v0 and vw_obs and cp.evaluate(HTML, 'vw') == v0 and cp.evaluate(STATE, 'vw') == vs0 and saved('vw').get('viewerTheme') == 'pill', f'{vw_obs}')
    tile_on('[data-vw-theme="gold"]'); cp.click('[data-vw-theme="gold"]'); cp.wait_for_timeout(2800); cp.mouse.move(5, 5); cp.wait_for_timeout(500)
    check('Viewer: a click still picks the style', saved('vw').get('viewerTheme') == 'gold' and 'viewer-theme-gold' in cp.evaluate(HTML, 'vw'))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
