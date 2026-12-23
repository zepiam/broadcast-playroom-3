"""Owner 2026-12-19.
MASK: the game screen can be made 80-120% of its default size and moved on X / Y, always inside the MASK frame,
  the side panel keeps a narrow strip, a left panel mirrors it, and ↺ puts size and place back to the default.
Clock: every clock style fills its box (no wide empty margin), on the Composer canvas and on the OBS page; after a
  resize or a new style the box shrinks to the clock, so the clock can be pushed right up to the canvas edge.
Serves the built dist/ pages (build first).
usage: BP3_TEST_ISOLATE=1 python tests/verify_mask_game_clock_fit.py [screenshot folder]"""
import json, os, re, sys, tempfile, threading, datetime
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-mkclk-'))
SH = Path(sys.argv[1]) if len(sys.argv) > 1 else tmp; SH.mkdir(parents=True, exist_ok=True)
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
res = []
def check(name, ok, info=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{info}]' if info else ''), flush=True)
src = (ROOT / 'src/composer_studio.js').read_text(encoding='utf-8')
i = src.index('id="compClockStyle"'); STY = [s for s in re.findall(r'<option value="([^"]+)"', src[i:src.index('</select>', i)]) if s != 'none']
STY = [k for k in STY if '$' not in k] + re.findall(r"\['(nx-[gk]\d+)'", open('src/clock_designs.js', encoding='utf-8').read())   # the drawn designs live in their own file
ws = [{'id': 'mk', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': 'techwhite', 'maskSide': 'right', 'maskGame': '16:9', 'maskCam': '1:1', 'z': 1},
      {'id': 'ck', 'type': 'clock', 'x': 1400, 'y': 880, 'width': 344, 'height': 125, 'clockMode': 'style', 'clockStyle': 'nx-ampm', 'z': 5},
      {'id': 'cc', 'type': 'clock', 'x': 300, 'y': 880, 'width': 300, 'height': 120, 'clockMode': 'style', 'clockStyle': 'cc1', 'z': 5}]
launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': ws}]})
def saved(wid):
    launch_dev._LAYOUT_CACHE = None
    d = json.loads(Path(launch_dev.LAYOUT_FILE).read_text(encoding='utf-8'))
    return next(w for p in d['pages'] for w in p['widgets'] if w['id'] == wid)
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
# the part of a clock really drawn, as a share of its box (same idea as the app's own measure, done here independently)
INK = """(id)=>{const w=document.getElementById('widget-'+id)||document.querySelector('.composer-widget[data-id="'+id+'"]');if(!w)return null;const a=w.getBoundingClientRect();
 let L=1e9,T=1e9,R=-1e9,B=-1e9;const add=r=>{if(!r||r.width<0.5||r.height<0.5)return;L=Math.min(L,r.left);T=Math.min(T,r.top);R=Math.max(R,r.right);B=Math.max(B,r.bottom)};
 const root=w.querySelector(':scope > .widget-inner')||w;   // the clock only: not the Composer's name badge or resize handles
 root.querySelectorAll('*').forEach(e=>{const c=getComputedStyle(e);if(c.display==='none'||c.visibility==='hidden'||(+c.opacity<0.02&&!e.getAnimations().length))return;
  if(e instanceof SVGElement){if(!(e instanceof SVGSVGElement)&&!['g','defs','stop','linearGradient','radialGradient','clipPath','mask','filter'].includes(e.tagName))add(e.getBoundingClientRect());return}
  const clr=x=>!x||x==='transparent'||/rgba\\([^)]*,\\s*0\\)$/.test(x);
  if(!clr(c.backgroundColor)||c.backgroundImage!=='none'||['Top','Right','Bottom','Left'].some(k=>parseFloat(c['border'+k+'Width'])>0&&!clr(c['border'+k+'Color'])))add(e.getBoundingClientRect());
  for(const n of e.childNodes)if(n.nodeType===3&&n.textContent.trim()){const r=document.createRange();r.selectNodeContents(n);add(r.getBoundingClientRect())}});
 return {fx:(R-L)/a.width,fy:(B-T)/a.height,l:(L-a.left)/a.width,r:(a.right-R)/a.width,t:(T-a.top)/a.height,b:(a.bottom-B)/a.height,inside:L>=a.left-1&&R<=a.right+1&&T>=a.top-1&&B<=a.bottom+1}}"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge'); ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    errs = []; ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errs.append(str(e)[:200])))
    app = ctx.new_page(); app.on('pageerror', lambda e: errs.append(str(e)[:200]))
    app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    c = info.value; c.wait_for_load_state('domcontentloaded'); c.set_viewport_size({'width': 1600, 'height': 1000}); c.wait_for_timeout(3000)
    sp = lambda: c.evaluate("BP3MaskSpaces('mk')")
    d0 = sp()
    check('MASK default place unchanged (game 1440x810 at 28,28)', d0['game'] == {'x': 28, 'y': 28, 'w': 1440, 'h': 810}, str(d0['game']))
    c.evaluate("ComposerStudio.selectWidget('mk'); ComposerStudio.openWidgetSettings('mk')"); c.wait_for_timeout(800)
    if not c.locator('#mkGameScale').is_visible(): c.click('[data-mk-acc="layout"]'); c.wait_for_timeout(300)
    check('layout card has game size, left-right and up-down sliders and a ↺ (off at default)',
          c.locator('#mkGameScale').is_visible() and c.locator('#mkGameX').is_visible() and c.locator('#mkGameY').is_visible() and c.locator('#mkGameReset').is_disabled())
    check('size slider runs 80-120, starts at 100', c.evaluate("[mkGameScale.min,mkGameScale.max,mkGameScale.value]") == ['80', '120', '100'])
    def setv(i, v):
        c.evaluate(f"(()=>{{const e=document.getElementById('{i}');e.value='{v}';e.dispatchEvent(new Event('input',{{bubbles:true}}));e.dispatchEvent(new Event('change',{{bubbles:true}}))}})()"); c.wait_for_timeout(700)
    def inside(s, W=1920, H=1080, m=28):
        g = s['game']; return g['x'] >= m and g['y'] >= m and g['x'] + g['w'] <= W - m and g['y'] + g['h'] <= H - m
    setv('mkGameScale', 120); s = sp()
    check('120 pct: the game screen is bigger, kept inside the frame, panel keeps a strip', 
          s['game']['w'] > 1700 and inside(s) and s['chat']['x'] >= s['game']['x'] + s['game']['w'] and 1920 - 28 - s['chat']['x'] - s['chat']['w'] >= 0, str(s['game']))
    check('120 pct: still 16:9', abs(s['game']['w'] / s['game']['h'] - 16 / 9) < 0.01)
    check('size saved to the layout', saved('mk').get('maskGameScale') == 120)
    c.screenshot(path=str(SH / 'mask_120.png'))
    setv('mkGameScale', 80); s = sp()
    check('80 pct: smaller (1152x648)', s['game']['w'] == 1152 and s['game']['h'] == 648, str(s['game']))
    setv('mkGameX', 1000); setv('mkGameY', 1000); s = sp()
    check('80 pct, X and Y at the far end: moved right and down, still inside the frame', s['game']['x'] > 500 and s['game']['y'] + s['game']['h'] == 1080 - 28 and inside(s), str(s['game']))
    check('the chat panel moves along and keeps clear of the game', s['chat']['x'] >= s['game']['x'] + s['game']['w'] and s['chat']['w'] > 40)
    check('X / Y saved', saved('mk').get('maskGameX') == 1000 and saved('mk').get('maskGameY') == 1000)
    for v in (0, 500, 1000):
        for sc in (80, 100, 120):
            setv('mkGameScale', sc); setv('mkGameX', v); setv('mkGameY', v)
            if not inside(sp()): check(f'inside the frame at size {sc} X/Y {v}', False, str(sp()['game']))
    check('every size and place tried stays inside the MASK frame', True)
    o = ctx.new_page(); o.clock.set_fixed_time(datetime.datetime(2026, 12, 5, 10, 8, 42)); o.goto(B + '/overlay.html'); o.wait_for_timeout(3500)
    o.screenshot(path=str(SH / 'mask_obs_moved.png'))
    hole = o.evaluate("(()=>{const s=BP3MaskSpaces&&BP3MaskSpaces('mk');return s&&s.game})()")
    check('OBS page uses the same game place', hole == sp()['game'], f'{hole} vs {sp()["game"]}')
    c.click('#mkGameReset'); c.wait_for_timeout(900)
    s = sp(); w = saved('mk')
    check('↺ puts size and place back to the default', s['game'] == d0['game'] and not any(k in w for k in ('maskGameScale', 'maskGameX', 'maskGameY')), str(s['game']))
    # left panel: default sits on the right, X slider reads right-end; moving it left keeps it inside
    c.evaluate("(()=>{const w=ComposerStudio.getActivePage().widgets.find(x=>x.id==='mk');w.maskSide='left';ComposerStudio.renderCanvasWidgets();ComposerStudio.saveState(true)})()"); c.wait_for_timeout(600)
    s = sp(); check('left panel, default: game on the right as before (x 452)', s['game']['x'] == 452, str(s['game']))
    c.evaluate("ComposerStudio.openWidgetSettings('mk')"); c.wait_for_timeout(600)
    if not c.locator('#mkGameScale').is_visible(): c.click('[data-mk-acc="layout"]'); c.wait_for_timeout(300)
    check('left panel: X slider shows the screen at the right end', c.evaluate("mkGameX.value") == '1000')
    setv('mkGameScale', 80); setv('mkGameX', 0); s = sp()
    check('left panel, X to the left: moves left, panel stays clear on the left, inside the frame',
          s['game']['x'] < 452 and inside(s) and s['chat']['x'] + s['chat']['w'] <= s['game']['x'], str(s['game']))
    c.click('#mkGameReset'); c.wait_for_timeout(600)
    # ── Clock ──
    f = c.evaluate(INK, 'ck')
    check('Composer: nx-ampm (the style in the owner picture) fills its 344x125 box on the height side (%.0f%%)' % (100 * f['fy']), f['fy'] > 0.94 and f['inside'], str(f))
    f = c.evaluate(INK, 'cc')
    check('Composer: cc1 circle (was a fixed 140 px) grows to its box height (%.0f%%)' % (100 * f['fy']), f['fy'] > 0.94 and f['inside'], str(f))
    c.locator('#widget-ck').screenshot(path=str(SH / 'clock_before_hug.png'))
    # resize the clock by its right handle: the box then shrinks to the clock
    c.evaluate("ComposerStudio.selectWidget('ck')"); c.wait_for_timeout(300)
    hb = c.locator('#widget-ck .handle-e').bounding_box()
    c.mouse.move(hb['x'] + hb['width'] / 2, hb['y'] + hb['height'] / 2); c.mouse.down(); c.mouse.move(hb['x'] + 30, hb['y'] + hb['height'] / 2, steps=5); c.mouse.up(); c.wait_for_timeout(1200)
    w = saved('ck'); f = c.evaluate(INK, 'ck')
    check('after a resize the box hugs the clock: fills both ways (%.0f%% x %.0f%%), box %sx%s' % (100 * f['fx'], 100 * f['fy'], w['width'], w['height']),
          f['fx'] > 0.94 and f['fy'] > 0.94 and f['inside'] and w['width'] < 200 and w['x'] == 1400, str(f))
    c.locator('#widget-ck').screenshot(path=str(SH / 'clock_after_hug.png'))
    # push it to the canvas right and bottom edges: the clock itself now reaches the edge
    c.evaluate("(()=>{const w=ComposerStudio.getActivePage().widgets.find(x=>x.id==='ck');w.x=1920-w.width;w.y=1080-w.height;ComposerStudio.renderCanvasWidgets();ComposerStudio.saveState(true)})()"); c.wait_for_timeout(1200)
    f = c.evaluate(INK, 'ck')
    check('pushed to the canvas corner, the clock is within 3%% of the right and bottom edges (r %.1f%%, b %.1f%%)' % (100 * f['r'], 100 * f['b']), 0 <= f['r'] < 0.03 and 0 <= f['b'] < 0.03)
    # a new style: the box follows the new shape
    c.evaluate("ComposerStudio.openWidgetSettings('cc')"); c.wait_for_timeout(800)
    c.select_option('#compClockStyle', 'nx-scoreboard'); c.wait_for_timeout(1500)
    w = saved('cc'); f = c.evaluate(INK, 'cc')
    check('new style (wide scoreboard): box reshapes to it, filled both ways (%sx%s, %.0f%% x %.0f%%)' % (w['width'], w['height'], 100 * f['fx'], 100 * f['fy']), f['fx'] > 0.94 and f['fy'] > 0.94 and f['inside'] and w['width'] / w['height'] > 2.5)
    # going through styles one after another (wide, tall, round...) must never shrink the clock (owner's bug report)
    opts = c.evaluate("[...document.querySelectorAll('#compClockStyle option')].map(o=>o.value).filter(v=>v&&v!=='none')")
    a0 = saved('cc'); area0 = a0['width'] * a0['height']; areas = []
    for k in range(3):
        for st in opts[:12]:
            c.select_option('#compClockStyle', st); c.wait_for_timeout(450)
    c.select_option('#compClockStyle', 'nx-scoreboard'); c.wait_for_timeout(1500)
    w2 = saved('cc'); f2 = c.evaluate(INK, 'cc')
    check('36 style changes in a row, then back to the scoreboard: same size as before (%sx%s vs %sx%s), still filled' % (w2['width'], w2['height'], a0['width'], a0['height']),
          abs(w2['width'] - a0['width']) <= 3 and abs(w2['height'] - a0['height']) <= 3 and f2['fx'] > 0.94 and f2['fy'] > 0.94 and f2['inside'], str(f2))
    cx0, cy0, cx2, cy2 = a0['x'] + a0['width'] / 2, a0['y'] + a0['height'] / 2, w2['x'] + w2['width'] / 2, w2['y'] + w2['height'] / 2
    check('and it stays where it was (centre within 3 px)', abs(cx0 - cx2) <= 3 and abs(cy0 - cy2) <= 3, f'{(cx0, cy0)} {(cx2, cy2)}')
    # every style on the OBS page: fills its box on one side, never spills out
    bad = []
    ws2 = [{'id': 'z%d' % k, 'type': 'clock', 'x': (n % 4) * 470, 'y': (n // 4) * 250, 'width': 440, 'height': 230, 'clockMode': 'style', 'clockStyle': st} for n, (k, st) in enumerate(enumerate(STY))]
    for b0 in range(0, len(ws2), 16):
        launch_dev._LAYOUT_CACHE = None; launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': [dict(x, y=x['y'] - (b0 // 4) * 250) for x in ws2[b0:b0 + 16]]}]})
        o.goto(B + '/overlay.html'); o.wait_for_timeout(3500)
        o.screenshot(path=str(SH / f'obs_clocks_{b0}.png'))
        for x in ws2[b0:b0 + 16]:
            f = o.evaluate(INK, x['id'])
            if not f or not f['inside'] or max(f['fx'], f['fy']) < 0.94: bad.append((x['clockStyle'], f and round(max(f['fx'], f['fy']), 2), f and f['inside']))
    check(f'OBS page: all {len(STY)} clock styles fill their box on one side and stay inside it', not bad, str(bad))
    d = ctx.new_page(); d.add_init_script("try{localStorage.setItem('bp_dock_modules_v3',JSON.stringify([{key:'status',enabled:true},{key:'giveaway',enabled:true},{key:'ask',enabled:true}]))}catch(e){}")
    d.goto(B + '/dock.html'); d.wait_for_timeout(2500)
    check('Dock: no Giveaway section (also with an old saved order that lists it)', not d.locator('#mod_giveaway').is_visible() and d.evaluate("!!document.getElementById('mod_status') && getComputedStyle(document.getElementById('mod_status')).display!=='none'"))
    check('Dock settings list has no Giveaway', d.evaluate("!document.getElementById('settingsModuleList').textContent.includes('Giveaway')"))
    check('no page errors', not errs, str(errs[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED')
sys.exit(0 if all(res) else 1)
