"""MASK widget: a full-screen frame that sits on top in OBS, with see-through holes for the game and the camera.
Checks on the OBS page (solid green page background, so anything drawn shows): for every style the game and camera
holes are see-through right through, with no border or glow drawn over their edges, at the size and shape chosen (game 16:9 / 4:3, camera 1:1 / 4:3 / 16:9), the
side panel is drawn, a left panel mirrors everything, the webcam switch off leaves no camera hole, colour choices change the frame, the slot labels stay off OBS,
moving patterns stay slow (transform / opacity only), away from the holes, and stop with their switch; the label shows the owner's own text (as plain text, box grown to fit), moves with X / Y and can be hidden;
ticked icons are drawn in their colour, size and place; an icon's caption sits on the chosen side and moves with it;
the label and the captions take the owner's font, colour, stroke and shadow. Checks in the Composer: the toolbar button, the labels on the editor canvas, the style tiles in pages of 6,
the folding cards (one open at a time, short enough to need no long scroll), the icon groups,
the caption box, its side buttons and the text look controls (two font groups incl. gaming fonts),
the selects, tones and reset saved to the layout, the slot numbers, and a new MASK going to the bottom layer.
usage: python tests/verify_mask.py"""
import io, json, math, os, re, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from PIL import Image
tmp = Path(tempfile.mkdtemp(prefix='bp3-mask-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.playroom_media.root = tmp / 'media'   # test pictures never go into the owner's playroom_uploads
BGPNG = tmp / 'bg test.png'   # 800 × 400: top half red, bottom half blue
_im = Image.new('RGB', (800, 400), (220, 30, 30)); _im.paste((30, 30, 220), (0, 200, 800, 400)); _im.save(BGPNG)
src = (ROOT / 'src' / 'composer_studio.js').read_text(encoding='utf-8')
blk = src[src.index('const MK_STYLES = ['):src.index('];', src.index('const MK_STYLES = ['))]
STYLES = [s for s, _ in re.findall(r"\['([a-z]+)', '([^']+)'\]", blk)]
jr = lambda v: math.floor(v + 0.5)   # JavaScript Math.round

def geo(side='right', game='16:9', cam='1:1', W=1920, H=1080):
    """The same sums as mkGeo in composer_studio.js."""
    s = max(0.05, H / 1080); m = jr(28 * s); pad = jr(18 * s)
    ga = 4 / 3 if game == '4:3' else 16 / 9; ca = {'1:1': 1, '4:3': 4 / 3, '16:9': 16 / 9}[cam]
    gh = H - 2 * m if game == '4:3' else jr(H * 0.75); gw = jr(gh * ga)
    if W - gw - 3 * m < jr(300 * s): gw = max(20, W - 3 * m - jr(300 * s)); gh = jr(gw / ga)
    g = {'x': m, 'y': m, 'w': gw, 'h': gh}
    p = {'x': 2 * m + gw, 'y': m, 'w': max(20, W - 3 * m - gw), 'h': H - 2 * m}
    cw = p['w'] - 2 * pad; ch = jr(cw / ca)
    if ch > p['h'] * 0.55: ch = jr(p['h'] * 0.55); cw = jr(ch * ca)
    c = {'x': p['x'] + jr((p['w'] - cw) / 2), 'y': p['y'] + p['h'] - pad - ch, 'w': cw, 'h': ch}
    if side == 'left':
        for r in (g, p, c): r['x'] = W - r['x'] - r['w']
    return g, p, c

srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def save(widgets):
    for k in range(20):   # Windows can hold the file for a moment while the page reads it: try again
        try:
            launch_dev._LAYOUT_CACHE = None
            launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': widgets}]}); return
        except PermissionError:
            if k == 19: raise
            time.sleep(0.1)
def BP3sp_full(cp, short):
    full = cp.evaluate("BP3MaskSpaces('k')")
    return bool(full and short) and full['chat']['h'] > short['chat']['h'] * 2 and short['chat']['y'] > full['chat']['y']
def layout_widgets():
    return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']
GREEN = "(()=>{const s=document.createElement('style');s.textContent='html,body{background:#00ff00!important}';document.head.append(s)})()"
green = lambda px: abs(px[0]) + abs(px[1] - 255) + abs(px[2]) < 40
def run(img, x, y, dx, dy):
    """Length of the see-through (green) stretch through (x, y) along one axis."""
    n = 0; a, b = x, y
    while 0 <= a < img.width and 0 <= b < img.height and green(img.getpixel((a, b))): n += 1; a += dx; b += dy
    a, b = x - dx, y - dy
    while 0 <= a < img.width and 0 <= b < img.height and green(img.getpixel((a, b))): n += 1; a -= dx; b -= dy
    return n
def hole_ok(img, r):
    cx, cy = r['x'] + r['w'] // 2, r['y'] + r['h'] // 2
    w, h = run(img, cx, cy, 1, 0), run(img, cx, cy, 0, 1)
    grid = all(green(img.getpixel((r['x'] + r['w'] * i // 6, r['y'] + r['h'] * j // 6))) for i in range(1, 6) for j in range(1, 6))
    ok = grid and abs(w - r['w']) <= 2 and abs(h - r['h']) <= 2
    return ok, f"{w}×{h} want {r['w']}×{r['h']}" + ('' if grid else ' (something drawn inside)')

CASES = [(st, {}) for st in STYLES] + [
    ('techwhite', {'maskSide': 'left'}), ('techwhite', {'maskGame': '4:3'}), ('neon', {'maskCam': '4:3'}),
    ('hud', {'maskCam': '16:9', 'maskSide': 'left'}), ('pixel', {'maskGame': '4:3', 'maskCam': '16:9', 'maskSide': 'left'})]
save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': 'techwhite'}])
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.continue_() if 'fonts.g' in r.request.url else r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_timeout(2500)
    o = ctx.new_page()
    panel_px = {}
    for st, extra in CASES:
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': st, **extra}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(300)
        o.evaluate(GREEN); o.wait_for_timeout(150)
        img = Image.open(io.BytesIO(o.screenshot())).convert('RGB')
        g, pn, c = geo(extra.get('maskSide', 'right'), extra.get('maskGame', '16:9'), extra.get('maskCam', '1:1'))
        gk, gd = hole_ok(img, g); ck, cd = hole_ok(img, c)
        probe = (pn['x'] + pn['w'] // 2, pn['y'] + int(pn['h'] * 0.3))
        drawn = not green(img.getpixel(probe)) and not green(img.getpixel((pn['x'] + pn['w'] // 2, 6)))
        tag = st + ('' if not extra else ' ' + ' '.join(f'{k[4:].lower()}={v}' for k, v in extra.items()))
        check(f'{tag}: game hole see-through', gk, gd)
        check(f'{tag}: camera hole see-through', ck, cd)
        check(f'{tag}: side panel and edges drawn', drawn, str(img.getpixel(probe)))
        if not extra: panel_px[st] = img.getpixel(probe)
    check(f'the {len(STYLES)} styles look different', len(set(panel_px.values())) >= len(STYLES) * 0.8 and len(panel_px) == len(STYLES), str(len(set(panel_px.values()))))
    check('no slot labels on the OBS page', o.evaluate("document.querySelectorAll('.mk-guide').length") == 0)
    an = o.evaluate("(()=>{const h=document.querySelector('.mk-host');return h.getAnimations({subtree:true}).length})()")
    check('a style without moving patterns: nothing animates', an == 0, str(an))
    # moving patterns: slow (5 s or longer), transform / opacity only (no repaint), never over the game or the camera,
    # the label and icons stay on top, and the off switch makes them stand still
    MV = r'''(()=>{const L=[...document.querySelectorAll('.mk-anim')];
      const an=document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('.mk-anim')).map(a=>[a.animationName,[...new Set(a.effect.getKeyframes().flatMap(k=>Object.keys(k).filter(x=>!['offset','easing','composite','computedOffset'].includes(x))))],a.effect.getTiming().duration]);
      return {n:L.length,boxes:L.map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(Math.round)}),an,top:!!document.querySelector('.mk-top .mk-badge'),still:document.querySelectorAll('.mk-a-still').length}})()'''
    hit = lambda b, q: b[0] < q['x'] + q['w'] - 1 and b[2] > q['x'] + 1 and b[1] < q['y'] + q['h'] - 1 and b[3] > q['y'] + 1
    movers, mv_bad, no_frame, ring_only = [], [], [], {}
    ring_near = lambda b, q: q and b[0] >= q['x'] - 61 and b[1] >= q['y'] - 61 and b[2] <= q['x'] + q['w'] + 61 and b[3] <= q['y'] + q['h'] + 61
    for side in ('right', 'left'):
        g_, pn_, c_ = geo(side)
        for st in STYLES:
            save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': st, 'maskSide': side}])
            o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(150)
            r = o.evaluate(MV)
            if not r['n']: continue
            if side == 'right': movers.append(st)
            if not r['top']: mv_bad.append(f'{st}/{side}: label not on top')
            if len(r['an']) != r['n']: mv_bad.append(f"{st}/{side}: {r['n']} layers but {len(r['an'])} moving")
            for b in r['boxes']:
                if hit(b, g_) or hit(b, c_): mv_bad.append(f'{st}/{side}: layer {b} over a hole')
            if side == 'right':   # owner: the motion belongs on the game and camera frames
                if not (any(ring_near(b, g_) for b in r['boxes']) and any(ring_near(b, c_) for b in r['boxes'])): no_frame.append(st)
                ring_only[st] = all(ring_near(b, g_) or ring_near(b, c_) for b in r['boxes'])
            for nm, props, dur in r['an']:
                if not set(props) <= {'transform', 'opacity'} or dur < 5000: mv_bad.append(f'{st}/{side}: {nm} {props} {dur} ms')
    check(f'{len(movers)} styles with moving patterns (20 or more)', len(movers) >= 20, ','.join(movers))
    check('moving patterns: 5 s or slower, transform / opacity only, never over the game or camera, label on top', not mv_bad, '; '.join(mv_bad[:6]) + (f' (+{len(mv_bad) - 6})' if len(mv_bad) > 6 else ''))
    check(f'every moving style has light moving on both the game frame and the camera frame ({len(movers)} styles)', not no_frame, ','.join(no_frame))
    check('arcade: only its frame bulbs move (the sliding dot row under the game is gone)', ring_only.get('arcade') is True)
    # speed: the owner's slider scales every moving layer; 100 % is the style's own speed; kept between 25 and 300
    DUR = "document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('.mk-anim')).map(a=>a.effect.getTiming().duration).sort((a,b)=>a-b)"
    sp = {}
    for v in (None, 200, 50, 10, 999):
        wd = {'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': 'aurora'}
        if v is not None: wd['maskAnimSpeed'] = v
        save([wd]); o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-anim')", timeout=15000); o.wait_for_timeout(200)
        sp[v] = o.evaluate(DUR)
    ratio = lambda v: [round(a / b, 2) for a, b in zip(sp[v], sp[None])]
    check('speed 200 % halves every duration, 50 % doubles it', sp[None] and set(ratio(200)) == {0.5} and set(ratio(50)) == {2.0}, f'{ratio(200)} {ratio(50)}')
    check('speed is kept between 25 % and 300 %', set(ratio(10)) == {4.0} and set(ratio(999)) == {0.33}, f'{ratio(10)} {ratio(999)}')
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': movers[0], 'maskAnim': False}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(300)
    r = o.evaluate(MV)
    check(f'{movers[0]} with "slow moving patterns" off: patterns drawn but standing still', r['n'] > 0 and r['still'] == r['n'] and not r['an'], str(r))
    # Windows "animation effects" off makes the browser ask for reduced motion. The owner's own switches decide instead:
    # a long label still slides and the patterns still move.
    o.emulate_media(reduced_motion='reduce')
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': movers[0], 'maskBadgeText': 'เล่นเรื่อยเปื่อยจ้าฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟ', 'maskBadgeMarquee': True}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-badge')", timeout=15000); o.wait_for_timeout(600)
    r = o.evaluate(MV); mq = o.evaluate("[...document.querySelectorAll('.mk-marq')].filter(g=>g.getAnimations().length).length")
    o.emulate_media(reduced_motion='no-preference')
    check('with Windows animation effects off (reduced motion): the long label still slides and the patterns still move', mq == 1 and len(r['an']) == r['n'] > 0, f"marquee {mq} {r}")
    # RPG name box (owner report): the sliding words run to the right end of the box, the same gap as on the left
    GAP = r'''(()=>{const b=document.querySelector('.mk-badge');const t=b.querySelector('text[data-mkfit]');const cr=document.getElementById(t.closest('[clip-path]').getAttribute('clip-path').match(/#([^)]+)/)[1]).querySelector('rect');
      const L=+cr.getAttribute('x'),R=L+(+cr.getAttribute('width'));const p=[...b.querySelectorAll('path')].map(e=>e.getBoundingClientRect()).filter(r=>r.left<=L&&r.right>=R).reduce((a,c)=>c.width<a.width?c:a);return [Math.round(L-p.left),Math.round(p.right-R)]})()'''
    for side in ('left', 'right'):
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': 'rpg', 'maskSide': side, 'maskCamOn': False, 'maskBadgeText': 'เล่นเรื่อยเปื่อยจ้าฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟฟ'}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-badge')", timeout=15000); o.wait_for_timeout(300)
        gp = o.evaluate(GAP)
        check(f'RPG ({side} panel): a long label runs to the right end of its box, same gap as the left', abs(gp[0] - gp[1]) <= 6, str(gp))
    # every style (new ones too): the label, with all the pieces drawn beside it, stays inside the side panel and never
    # reaches the game screen, for short, medium and 80-letter labels, sliding or shrunk, panel on either side
    FIT = r'''(()=>{const b=document.querySelector('.mk-badge');if(!b)return null;const box=[];
      for(const e of b.querySelectorAll('rect,path,circle,ellipse,polygon,line,text')){if(e.closest('clipPath'))continue;let r=e.getBoundingClientRect();if(!r.width&&!r.height)continue;
        let L=r.left,R=r.right;const cg=e.closest('[clip-path]');if(cg){const id=cg.getAttribute('clip-path').match(/#([^)]+)/)[1];const cr=document.getElementById(id).querySelector('rect');const x=+cr.getAttribute('x'),w=+cr.getAttribute('width');L=Math.max(L,x);R=Math.min(R,x+w)}
        box.push([L,R])}
      return {l:Math.round(Math.min(...box.map(q=>q[0]))),r:Math.round(Math.max(...box.map(q=>q[1])))}})()'''
    MED = 'MEN9CH STREAM'; LNG = ('ยินดีต้อนรับทุกคนเข้าสู่ไลฟ์ครับ WELCOME TO THE STREAM ' * 3)[:80]
    bad = []
    for st in STYLES:
        for side in ('right', 'left'):
            for txt, mq in ((MED, True), ('ยินดีต้อนรับทุกคนเข้าสู่ไลฟ์ครับผม', True), (LNG, True), (LNG, False)):
                save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': st, 'maskSide': side, 'maskBadgeText': txt, 'maskBadgeMarquee': mq}])
                o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-badge')", timeout=15000); o.wait_for_timeout(120)
                fb = o.evaluate(FIT); g_, pn, _c = geo(side)
                if not fb or fb['l'] < pn['x'] - 2 or fb['r'] > pn['x'] + pn['w'] + 2: bad.append(f"{st}/{side}/{txt[:8]}/{'slide' if mq else 'fit'}: {fb} panel {pn['x']}-{pn['x'] + pn['w']}")
    # carbon (words only, as the owner asked): 'MEN9CH STREAM' stands still and whole at 1920; words never cut off
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': 'carbon', 'maskBadgeText': MED}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-badge')", timeout=15000); o.wait_for_timeout(600)
    cb = o.evaluate("(()=>{const b=document.querySelector('.mk-badge');const t=b.querySelector('text');return {n:b.querySelectorAll('path,rect:not(clipPath rect),circle').length,moving:document.getAnimations().length,squeezed:t.hasAttribute('textLength'),txt:t.textContent}})()")
    check('carbon label: words only (no stripes), MEN9CH STREAM whole and still', cb['n'] == 0 and cb['moving'] == 0 and cb['txt'] == MED, str(cb))
    for st in ('carbon', 'sumi', 'esports', 'vaporwave'):
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': st, 'maskBadgeText': LNG, 'maskBadgeMarquee': False}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-badge')", timeout=15000); o.wait_for_timeout(600)
        sq = o.evaluate("(()=>{const t=document.querySelector('.mk-badge text[data-mkfit]');const r=t.getBoundingClientRect();const cr=document.getElementById(t.closest('[clip-path]').getAttribute('clip-path').match(/#([^)]+)/)[1]).querySelector('rect');const x=+cr.getAttribute('x'),w=+cr.getAttribute('width');return {l:Math.round(r.left-x),r:Math.round(x+w-r.right)}})()")
        check(f'{st}: a long label shrunk to fit shows every letter (nothing cut at the frame edges)', sq['l'] >= -1 and sq['r'] >= -1, str(sq))
    check(f'all {len(STYLES)} styles: the label and its pieces stay inside the side panel (never over the game screen)', not bad, '; '.join(bad[:6]) + (f' (+{len(bad) - 6})' if len(bad) > 6 else ''))
    # colour choices
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'minimal', 'maskBase': '#ff0000'}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(300)
    o.evaluate(GREEN); img = Image.open(io.BytesIO(o.screenshot())).convert('RGB')
    _, pn, _ = geo(); px = img.getpixel((pn['x'] + pn['w'] // 2, pn['y'] + int(pn['h'] * 0.3)))
    check('frame colour follows the chosen colour', px[0] > 150 and px[1] < 90 and px[2] < 90, str(px))
    fills = o.evaluate("[...document.querySelectorAll('.mk-svg [stroke], .mk-svg stop')].map(e=>(e.getAttribute('stroke')||'')+(e.getAttribute('stop-color')||'')).join(' ')")
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'royal', 'maskA1': '#12ab34', 'maskA2': '#56cd78'}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(300)
    svg = o.evaluate("document.querySelector('.mk-svg').outerHTML")
    check('main and second colours used in the frame', '#12ab34' in svg and '#56cd78' in svg and '#12ab34' not in fills)
    # webcam switched off: no camera hole, the panel is solid where it was, the game hole is unchanged
    for st in ('techwhite', 'neon'):
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': st, 'maskCamOn': False}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(300)
        o.evaluate(GREEN); o.wait_for_timeout(150); img = Image.open(io.BytesIO(o.screenshot())).convert('RGB')
        g, pn, c = geo()
        gk, gd = hole_ok(img, g)
        solid = sum(green(img.getpixel((pn['x'] + pn['w'] * i // 8, pn['y'] + pn['h'] * j // 10))) for i in range(1, 8) for j in range(1, 10))
        check(f'{st} webcam off: game hole still see-through', gk, gd)
        check(f'{st} webcam off: no camera hole, panel drawn solid', solid == 0 and not green(img.getpixel((c['x'] + c['w'] // 2, c['y'] + c['h'] // 2))), f'{solid} see-through points in the panel')
    # label: own text, sized box, moved, hidden; icons
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwhite'}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(300)
    BADGE = "(()=>{const b=document.querySelector('.mk-badge');if(!b)return null;const sh=[...b.querySelectorAll('rect,path,circle')].filter(e=>!e.closest('clipPath')).map(e=>e.getBoundingClientRect());const r=sh.length?{x:Math.min(...sh.map(q=>q.x)),y:Math.min(...sh.map(q=>q.y)),width:Math.max(...sh.map(q=>q.right))-Math.min(...sh.map(q=>q.x)),height:Math.max(...sh.map(q=>q.bottom))-Math.min(...sh.map(q=>q.y))}:b.getBoundingClientRect(),t=b.querySelector('text');return {text:t.textContent,x:Math.round(r.x+r.width/2),y:Math.round(r.y+r.height/2),w:Math.round(r.width),tags:b.querySelectorAll('b,script,img').length}})()"
    b0 = o.evaluate(BADGE)
    _, pn, _ = geo()
    check('label shows the style word, centred at the top of the panel', b0 and b0['text'] == 'LIVE' and abs(b0['x'] - (pn['x'] + pn['w'] / 2)) <= 3 and abs(b0['y'] - (pn['y'] + 58)) <= 4, str(b0))
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwhite', 'maskBadgeText': '<b>สวัสดีครับทุกคน</b>', 'maskBadgeX': 500, 'maskBadgeY': 900,
           'maskIcons': {'chat': {'x': 100, 'y': 500}, 'youtube': {'x': 900, 'y': 100}, 'nope': {'x': 1, 'y': 1}}, 'maskIconColor': '#ff0000', 'maskIconSize': 60}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(300)
    b1 = o.evaluate(BADGE)
    check("label shows the owner's text as plain text", b1 and b1['text'] == '<b>สวัสดีครับทุกคน</b>' and b1['tags'] == 0, str(b1))
    check('label box grows to fit longer text', b1 and b1['w'] > b0['w'] + 60, f"{b0['w']} -> {b1 and b1['w']}")
    check('label moves with X / Y (50% across, 90% down)', b1 and abs(b1['x'] - 960) <= 4 and abs(b1['y'] - 972) <= 4, str(b1))
    ic = o.evaluate("[...document.querySelectorAll('.mk-icon')].map(g=>{const r=g.getBoundingClientRect();return {k:g.dataset.mkIcon,x:Math.round(r.x+r.width/2),y:Math.round(r.y+r.height/2),w:Math.round(r.width),fill:g.querySelector('path').getAttribute('fill')}})")
    check('ticked icons drawn in their colour, size and place (unknown ones ignored)',
          [i['k'] for i in ic] == ['chat', 'youtube'] and all(i['fill'] == '#ff0000' and 50 <= i['w'] <= 62 for i in ic)
          and abs(ic[0]['x'] - 192) <= 6 and abs(ic[0]['y'] - 540) <= 6 and abs(ic[1]['x'] - 1728) <= 6 and abs(ic[1]['y'] - 108) <= 6, str(ic))
    # icon captions and the text look
    cap_icons = {'chat': {'x': 300, 'y': 500, 'text': 'แชทเลย', 'pos': 'right'}, 'youtube': {'x': 500, 'y': 500, 'text': 'SUB', 'pos': 'left'},
                 'discord': {'x': 700, 'y': 300, 'text': 'Join', 'pos': 'top'}, 'heart': {'x': 700, 'y': 700, 'text': 'กดติดตาม', 'pos': 'bottom'}, 'game': {'x': 900, 'y': 900, 'text': '   '}}
    look = {'maskBadgeText': 'กดติดตาม', 'maskBadgeFont': 'Orbitron', 'maskBadgeColor': '#ff00aa', 'maskBadgeStroke': True, 'maskBadgeStrokeW': 3, 'maskBadgeStrokeC': '#112233',
            'maskBadgeShadow': True, 'maskBadgeShadowB': 6, 'maskBadgeShadowC': '#445566', 'maskITFont': 'Bungee', 'maskITSize': 40, 'maskITStroke': True}
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwhite', 'maskIconColor': '#ff0000', 'maskIconSize': 60, 'maskIcons': cap_icons, **look}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(500)
    CAP = "Object.fromEntries([...document.querySelectorAll('.mk-icon')].map(g=>{const p=g.querySelector('path').getBoundingClientRect(),t=g.querySelector('text');const r=t&&t.getBoundingClientRect();return [g.dataset.mkIcon,{ix:p.x,iy:p.y,ir:p.right,ib:p.bottom,icx:p.x+p.width/2,icy:p.y+p.height/2,t:t&&t.textContent,tx:r&&r.x,ty:r&&r.y,tr:r&&r.right,tb:r&&r.bottom,tcx:r&&r.x+r.width/2,tcy:r&&r.y+r.height/2,ff:t&&t.getAttribute('font-family'),fill:t&&t.getAttribute('fill'),fs:t&&t.getAttribute('font-size'),stroke:t&&t.getAttribute('stroke')}]}))"
    cp0 = o.evaluate(CAP)
    c, y_, d_, h_ = cp0['chat'], cp0['youtube'], cp0['discord'], cp0['heart']
    check('icon captions sit on the chosen side: right, left, above, below',
          c['t'] == 'แชทเลย' and c['tx'] > c['ir'] and abs(c['tcy'] - c['icy']) <= 5 and y_['t'] == 'SUB' and y_['tr'] < y_['ix'] and abs(y_['tcy'] - y_['icy']) <= 5
          and d_['tb'] < d_['iy'] and abs(d_['tcx'] - d_['icx']) <= 5 and h_['ty'] > h_['ib'] and abs(h_['tcx'] - h_['icx']) <= 5, json.dumps(cp0, ensure_ascii=False)[:600])
    check('an icon with no text shows the icon only', cp0['game']['t'] is None)
    check("captions take the owner's font, size and stroke, in the icon colour", all('Bungee' in (q['ff'] or '') and q['fill'] == '#ff0000' and q['fs'] == '40' and q['stroke'] == '#000000' for q in (c, y_, d_, h_)), str(c))
    bt = o.evaluate("(()=>{const t=document.querySelector('.mk-badge text'),f=t.getAttribute('filter'),id=f&&f.slice(5,-1),fe=id&&document.getElementById(id);const h=t.outerHTML;return {ff:t.getAttribute('font-family'),fill:t.getAttribute('fill'),stroke:t.getAttribute('stroke'),sw:t.getAttribute('stroke-width'),flood:fe&&fe.querySelector('feDropShadow').getAttribute('flood-color'),dup:(h.match(/ fill=/g)||[]).length+(h.match(/ font-family=/g)||[]).length+(h.match(/ stroke=/g)||[]).length}})()")
    check("label takes the owner's font, colour, stroke and shadow", bt['ff'].startswith("'Orbitron'") and bt['fill'] == '#ff00aa' and bt['stroke'] == '#112233' and bt['sw'] == '6' and bt['flood'] == '#445566' and bt['dup'] == 3, str(bt))
    o.evaluate("BP3I18N.setLang('en')"); o.wait_for_timeout(1200)
    en = o.evaluate("[document.querySelector('.mk-badge text').textContent, document.querySelector('.mk-icon[data-mk-icon=\"heart\"] text').textContent]")
    o.evaluate("BP3I18N.setLang('th')"); o.wait_for_timeout(500)
    check("OBS page in English mode keeps the owner's label and caption words", en == ['กดติดตาม', 'กดติดตาม'], str(en))
    check('chosen Google fonts are loaded on the OBS page', o.evaluate("!!document.getElementById('bp3font-Orbitron') && !!document.getElementById('bp3font-Bungee')"))
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwhite', 'maskIconColor': '#ff0000', 'maskIconSize': 60,
           'maskIcons': {**cap_icons, 'chat': {**cap_icons['chat'], 'x': 400, 'y': 600}}, **look}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(500)
    c2 = o.evaluate(CAP)['chat']
    check('a caption moves together with its icon', abs((c2['tcx'] - c['tcx']) - 192) <= 3 and abs((c2['tcy'] - c['tcy']) - 108) <= 3 and abs((c2['icx'] - c['icx']) - 192) <= 3, f"{c2['tcx'] - c['tcx']:.1f} {c2['tcy'] - c['tcy']:.1f}")
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'neon', 'maskBadgeOn': False}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(300)
    check('label switched off is gone', o.evaluate("document.querySelectorAll('.mk-badge').length") == 0)
    # the switch takes the whole label away, frame and all, in every style (room for the streamer's own logo)
    BB = "(()=>{const b=document.querySelector('.mk-badge');if(!b)return null;const r=b.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(Math.round)})()"
    left = []
    for sid in STYLES:
        shots = {}
        for on in (True, False):
            save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': sid, 'maskBadgeOn': on, 'maskAnim': False}])
            o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(200)
            if on: box = o.evaluate(BB)
            shots[on] = Image.open(io.BytesIO(o.screenshot())).convert('RGB')
        if not box: left.append(sid + ':nobox'); continue
        x, y, bw, bh = box; area = (max(0, x), max(0, y), min(1920, x + bw), min(1080, y + bh))
        a_on, a_off = shots[True].crop(area), shots[False].crop(area)
        diff = sum(1 for p1, p2 in zip(a_on.getdata(), a_off.getdata()) if sum(abs(u - v) for u, v in zip(p1, p2)) > 60)
        if diff < max(200, 0.015 * bw * bh): left.append(f'{sid}:{diff}')
    check('label switch off removes the whole label frame in every style', not left, str(left))
    # a long label: the frame stays the same width, the words slide slowly inside it (or shrink to fit when sliding is off)
    LONG = 'fasasfafsasfasfasfasfasf ยินดีต้อนรับทุกคนครับ'
    FR = "(()=>{const b=document.querySelector('.mk-badge');const f=[...b.querySelectorAll('rect,path,circle')].filter(e=>!e.closest('clipPath')).map(e=>e.getBoundingClientRect().width);const g=b.querySelector('.mk-marq');const t=b.querySelector('text');return {frame:Math.round(Math.max(0,...f)),marq:!!g,dur:g?parseFloat(getComputedStyle(g).animationDuration):0,clip:!!t.closest('[clip-path]'),fs:parseFloat(t.getAttribute('font-size')),txt:t.textContent}})()"
    for st in ('techwhite', 'neon', 'rpg', 'comic'):
        got = []
        for txt, mq in (('ABCDEFGHIJKLMNOPQRSTUVWXYZ', True), (LONG + LONG, True), (LONG, False)):
            save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': st, 'maskBadgeText': txt, 'maskBadgeMarquee': mq}])
            o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-badge')", timeout=15000); o.wait_for_timeout(250)
            got.append(o.evaluate(FR))
        a, b, c = got
        check(f'{st}: a long label keeps the same frame width; the words slide inside it, slowly', abs(a['frame'] - b['frame']) <= 2 and a['marq'] and b['marq'] and a['clip'] and b['dur'] > a['dur'] >= 8 and b['txt'] == (LONG + LONG)[:80], f"{a} | {b}")
        check(f'{st}: sliding off: no movement, the words shrink to fit the same frame', not c['marq'] and c['clip'] and abs(c['frame'] - a['frame']) <= 2 and c['fs'] < a['fs'], str(c))
    loops = o.evaluate("document.getAnimations().map(a=>[a.animationName,a.effect.getKeyframes().every(k=>Object.keys(k).filter(x=>!['offset','easing','composite','computedOffset'].includes(x)).join()==='transform')])")
    check('the sliding label moves with transform only', loops == [] or all(l == ['mk-marq', True] for l in loops), str(loops))
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwhite', 'maskBadgeText': 'LIVE NOW'}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-badge')", timeout=15000); o.wait_for_timeout(250)
    check('a short label stays still (no sliding)', o.evaluate("document.querySelectorAll('.mk-marq').length") == 0 and o.evaluate("document.getAnimations().length") == 0)
    # the other words inside the styles can be changed or hidden
    WORDS = "[...document.querySelectorAll('.mk-svg text')].map(t=>t.textContent)"
    for st, words, want, gone in (('rpg', {'rpgChat': 'แชทสด'}, ['แชทสด'], ['COMMENT']), ('rpg', {'rpgChat': ''}, [], ['COMMENT']),
                                  ('techwear', {'twTop': 'NOW PLAYING', 'twNum': '// EP.12', 'twStrip': 'MEN9CH // STREAM'}, ['NOW PLAYING', '// EP.12', 'MEN9CH // STREAM'], ['CURRENT', '// 0303', '#0303 // STREAM']),
                                  ('sumi', {'sumiSeal': 'สด'}, ['สด'], ['ON AIR']), ('blueprint', {'bpScreen': 'จอเกม'}, ['จอเกม 16:9'], ['SCREEN 16:9']), ('blueprint', {'bpScreen': ''}, [], ['SCREEN 16:9']),
                                  ('pixel', {'pixHearts': '★★★'}, ['★★★'], ['♥♥♥']), ('rpg', {}, ['COMMENT'], [])):
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': st, 'maskWords': words}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(250)
        got = o.evaluate(WORDS)
        check(f'{st} words {words or "(style default)"}: shown as typed, the old words gone', all(x in got for x in want) and not any(x in got for x in gone), str(got))
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwear', 'maskWords': {'twTop': 'กดติดตาม'}, 'maskBadgeFont': 'Orbitron', 'maskBadgeColor': '#ff00aa'}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(250)
    tw_ = o.evaluate("(()=>{const t=[...document.querySelectorAll('.mk-svg text')].find(t=>t.textContent==='กดติดตาม');return t&&{ff:t.getAttribute('font-family'),fill:t.getAttribute('fill')}})()")
    o.evaluate("BP3I18N.setLang('en')"); o.wait_for_timeout(1000)
    tw_en = o.evaluate(WORDS); o.evaluate("BP3I18N.setLang('th')"); o.wait_for_timeout(400)
    check("a style word takes the label's font and colour, and English mode keeps it as typed", bool(tw_) and tw_['ff'].startswith("'Orbitron'") and tw_['fill'] == '#ff00aa' and 'กดติดตาม' in tw_en, str((tw_, tw_en[:4])))
    # each icon can have its own colour; the others keep the shared colour
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwhite', 'maskIconColor': '#ff0000',
           'maskIcons': {'chat': {'x': 100, 'y': 500, 'color': '#00ff00', 'text': 'แชท'}, 'youtube': {'x': 900, 'y': 100, 'text': 'YT'}, 'heart': {'x': 500, 'y': 500, 'color': 'nope'}}}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-icon')", timeout=15000); o.wait_for_timeout(250)
    icf = o.evaluate("Object.fromEntries([...document.querySelectorAll('.mk-icon')].map(g=>[g.dataset.mkIcon,[g.querySelector('path').getAttribute('fill'),g.querySelector('text')&&g.querySelector('text').getAttribute('fill')]]))")
    # v3.150: one icon's own caption look (font, colour, size, stroke) next to an icon using the shared look
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwhite', 'maskIconColor': '#ff0000',
           'maskIcons': {'chat': {'x': 100, 'y': 500, 'color': '#00ff00', 'text': 'แชท', 'tOwn': True, 'tColor': '#0000ff', 'tFont': 'Orbitron', 'tSize': 50, 'tStroke': True},
                         'youtube': {'x': 900, 'y': 100, 'text': 'YT'}}}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-icon text')", timeout=15000); o.wait_for_timeout(250)
    ict = o.evaluate("Object.fromEntries([...document.querySelectorAll('.mk-icon')].map(g=>{const t=g.querySelector('text');return [g.dataset.mkIcon,[g.querySelector('path').getAttribute('fill'),t.getAttribute('fill'),t.getAttribute('font-family'),t.getAttribute('font-size'),t.getAttribute('stroke')]]}))")
    check('an icon can have its own caption font, colour, size and stroke; the icon keeps its own colour; other icons keep the shared look',
          ict['chat'][0] == '#00ff00' and ict['chat'][1] == '#0000ff' and ict['chat'][2].startswith("'Orbitron'") and ict['chat'][3] == '50' and ict['chat'][4]
          and ict['youtube'][1] == '#ff0000' and ict['youtube'][3] == '28' and not ict['youtube'][4], str(ict))
    # v3.150: an emptied label is an empty plate; older layouts with empty text still show the style's word
    BT = "[...document.querySelectorAll('.mk-badge text')].map(t=>t.textContent).join('|')"
    for blank, want in ((True, ''), (False, 'LIVE')):
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'techwhite', 'maskBadgeText': '', 'maskBadgeBlank': blank}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-badge')", timeout=15000); o.wait_for_timeout(250)
        got = o.evaluate(BT)
        check(f"label text emptied on purpose={blank}: the plate shows {want or 'nothing'}", got == want and o.evaluate("!!document.querySelector('.mk-badge rect, .mk-badge path')"), repr(got))
    # v3.150: the chat area can be shorter and sit higher or lower; the rpg chat header moves with it and takes its own look
    HD = "(()=>{const t=[...document.querySelectorAll('.mk-svg text')].find(t=>t.textContent==='COMMENT');return t&&{y:+t.getAttribute('y'),ff:t.getAttribute('font-family'),fill:t.getAttribute('fill')}})()"
    ys = {}
    for key, extra in (('full', {}), ('top', {'maskChatH': 50, 'maskChatY': 0}), ('bottom', {'maskChatH': 50, 'maskChatY': 1000}), ('mid', {'maskChatH': 50, 'maskChatY': 500})):
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'rpg', **extra}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(250)
        ys[key] = (o.evaluate(HD) or {}).get('y')
    check('a shorter chat area at the top keeps the header in place; at the bottom and middle it moves down', ys['full'] is not None and ys['top'] == ys['full'] and ys['bottom'] > ys['mid'] > ys['top'], str(ys))
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'rpg', 'maskWordFont': 'Orbitron', 'maskWordColor': '#00ffcc', 'maskBadgeFont': 'Bungee'}])
    o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(250)
    hd = o.evaluate(HD); bd_ = o.evaluate("document.querySelector('.mk-badge text').getAttribute('font-family')")
    check("the chat header takes its own font and colour; the label keeps its own font", bool(hd) and hd['ff'].startswith("'Orbitron'") and hd['fill'] == '#00ffcc' and bd_.startswith("'Bungee'"), str((hd, bd_)))
    # the owner's own background picture: fills the frame, zoom and X / Y move it, holes stay see-through, patterns give way
    req = urllib.request.Request(B + '/api/playroom/import', data=BGPNG.read_bytes(), headers={'Content-Type': 'application/octet-stream', 'X-Filename': 'bg%20test.png'})
    bgu = json.loads(urllib.request.urlopen(req).read())['url']
    check("the picture is stored in the test media folder, not the owner's", (tmp / 'media' / bgu.split('/')[-1]).is_file(), bgu)
    BGA = "(()=>{const i=document.querySelector('.mk-bg-img');return i&&['x','y','width','height'].map(k=>Math.round(+i.getAttribute(k)))})()"
    for zoom, bx, by, want, px in ((100, 500, 500, [-120, 0, 2160, 1080], None), (200, 0, 1000, [0, -1080, 4320, 2160], (30, 30, 220)), (200, 1000, 0, [-2400, 0, 4320, 2160], (220, 30, 30))):
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': 'aurora', 'maskBgImg': bgu, 'maskBgW': 800, 'maskBgH': 400, 'maskBgZoom': zoom, 'maskBgX': bx, 'maskBgY': by}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(700)
        o.evaluate(GREEN); o.wait_for_timeout(150)
        img = Image.open(io.BytesIO(o.screenshot())).convert('RGB'); g, pn, c = geo()
        got = o.evaluate(BGA); gk, gd = hole_ok(img, g); ck, cd = hole_ok(img, c)
        pv = img.getpixel((pn['x'] + pn['w'] // 2, pn['y'] + int(pn['h'] * 0.3)))
        near = px is None or all(abs(a - b) < 40 for a, b in zip(pv, px))
        check(f'background picture zoom {zoom}% X {bx / 10:.0f}% Y {by / 10:.0f}%: placed right, holes see-through, picture shows in the panel', got == want and gk and ck and near, f'{got} want {want} {gd} {cd} {pv}')
    mv = o.evaluate("[document.querySelectorAll('.mk-anim').length, !!document.querySelector('.mk-top'), document.querySelectorAll('.mk-badge').length]")
    pb = o.evaluate("[...document.querySelectorAll('.mk-anim')].map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(Math.round)})")
    g_, pn_, c_ = geo('right')
    check('with a picture the moving background patterns are gone, the light on the game and camera frames keeps moving; the label stays',
          mv[0] > 0 and all(ring_near(b, g_) or ring_near(b, c_) for b in pb) and any(ring_near(b, c_) for b in pb) and mv[2] == 1 and o.evaluate("document.querySelectorAll('.mk-anim svg').length") == len([a for a in o.evaluate("document.getAnimations().map(a=>a.animationName)") if str(a).startswith('mk-a')]), str((mv, pb[:3])))
    for bad in ('https://example.com/x.png', 'javascript:alert(1)', '/playroom-media/../launch_dev.py', '"><script>'):
        save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'maskStyle': 'aurora', 'maskBgImg': bad}])
        o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.mk-svg')", timeout=15000); o.wait_for_timeout(200)
        check(f'a picture address from outside the app is ignored: {bad[:24]}', o.evaluate("!document.querySelector('.mk-bg-img') && document.querySelectorAll('.mk-anim').length > 0"))
    check("each icon in its own colour, its caption keeps the text colour (v3.150); icons without one use the shared colour; a bad colour is ignored",
          icf.get('chat', [None])[0] == '#00ff00' and icf['chat'][1] == '#ff0000' and icf.get('youtube') == ['#ff0000', '#ff0000'] and icf.get('heart', [None])[0] == '#ff0000', str(icf))
    o.close()
    # ── Composer ──
    save([{'id': 'k', 'type': 'mask', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'isFullScreen': True, 'maskStyle': 'techwhite', 'z': 1},
          {'id': 'c', 'type': 'chat', 'x': 1440, 'y': 150, 'width': 420, 'height': 480, 'z': 2}])
    with app.expect_popup() as info: app.evaluate("openToolWindow('composer')")
    cp = info.value; cp.wait_for_load_state('domcontentloaded'); cp.wait_for_timeout(2500)
    lbl = cp.evaluate("(()=>{const b=document.querySelector('.btn-add-widget[data-widget-type=\"mask\"]');return b?[b.querySelector('.comp-widget-icon').textContent,(b.querySelector('.comp-widget-label')||{}).textContent]:null})()")
    check('toolbar button 🎭 MASK', lbl == ['🎭', 'MASK'], str(lbl))
    gl = cp.evaluate("[...document.querySelectorAll('#widget-k .mk-guide text')].map(t=>t.textContent)")
    check('editor canvas labels the slots', any('16:9' in t for t in gl) and any('1:1' in t for t in gl) and len(gl) >= 3, str(gl))
    cp.evaluate("ComposerStudio.selectWidget('k'); ComposerStudio.openWidgetSettings('k')"); cp.wait_for_timeout(900)
    def opn(key):   # the settings cards fold; open the one the next step uses
        cp.evaluate("k=>{const s=document.querySelector('[data-mk-sec=\"'+k+'\"]');if(!s.classList.contains('open'))s.querySelector('[data-mk-acc]').click()}", key); cp.wait_for_timeout(200)
    acc = cp.evaluate("(()=>{const s=[...document.querySelectorAll('.mk-sec')];return {n:s.length,open:s.filter(x=>x.classList.contains('open')).map(x=>x.dataset.mkSec)}})()")
    check('settings in 7 folding cards, the style card open first', acc == {'n': 7, 'open': ['style']}, str(acc))
    opn('icons')
    acc = cp.evaluate("(()=>{const s=[...document.querySelectorAll('.mk-sec')];return s.filter(x=>x.classList.contains('open')).map(x=>x.dataset.mkSec)})()")
    tall = cp.evaluate("(()=>{const s=[...document.querySelectorAll('.mk-sec')];return Math.round(s[s.length-1].getBoundingClientRect().bottom-s[0].getBoundingClientRect().top)})()")
    check('opening a card closes the others; the whole panel stays short', acc == ['icons'] and tall < 900, f'{acc} {tall}px')
    grp = cp.evaluate("(()=>{const c=[...document.querySelectorAll('#mkIcons [data-mk-icon]')];const by={};c.forEach(x=>by[x.dataset.mkCat]=(by[x.dataset.mkCat]||0)+1);return {n:c.length,by,shown:c.filter(x=>x.style.display!=='none').length,tabs:document.querySelectorAll('#mkIconTabs .mk-tab').length}})()")
    check('50+ icons in 4 groups, one group shown at a time', grp['n'] >= 50 and grp['tabs'] == 4 and grp['shown'] == grp['by'].get('live') and all(v >= 10 for v in grp['by'].values()), str(grp))
    cp.click('[data-mk-tab="sns"]'); cp.wait_for_timeout(200)
    sns = cp.evaluate("[...document.querySelectorAll('#mkIcons [data-mk-icon]')].filter(x=>x.style.display!=='none').map(x=>x.dataset.mkIcon)")
    check('social group has Discord, YouTube, Twitch, TikTok, Facebook, Instagram, X, Kick, LINE', all(k in sns for k in ('discord', 'youtube', 'twitch', 'tiktok', 'facebook', 'instagram', 'x', 'kick', 'line')), str(sns))
    cp.click('[data-mk-tab="live"]'); cp.wait_for_timeout(200)
    opn('style')
    SHOWN = "[...document.querySelectorAll('#mkStyleGrid [data-mk-style]')].filter(x=>x.style.display!=='none').map(x=>x.dataset.mkStyle)"
    def goto(sid, pick=True):   # open the style's tab and page (as the owner would), then click it
        grp, pg = cp.evaluate("s=>{const t=document.querySelector('#mkStyleGrid [data-mk-style=\"'+s+'\"]');return [t.dataset.mkGrp,t.dataset.mkPage]}", sid)
        cp.click(f'[data-mk-stab="{grp}"]'); cp.wait_for_timeout(200)
        cp.evaluate("s=>document.querySelector(s).click()", f'#mkPager [data-mk-goto="{pg}"]'); cp.wait_for_timeout(250)
        if pick: cp.click(f'[data-mk-style="{sid}"]'); cp.wait_for_timeout(2800)
    tiles = cp.evaluate("(()=>{const t=[...document.querySelectorAll('#mkStyleGrid [data-mk-style]')];return {n:t.length,shown:t.filter(x=>x.style.display!=='none').length,svg:document.querySelectorAll('#mkStyleGrid svg').length,guides:document.querySelectorAll('#mkStyleGrid .mk-guide').length,tabs:[...document.querySelectorAll('#mkStyleTabs .mk-tab')].map(b=>[b.dataset.mkStab,b.textContent.trim(),b.classList.contains('active')]),grp:t.map(x=>[x.dataset.mkStyle,x.dataset.mkGrp])}})()")
    ANIM = [s for s, g in tiles['grp'] if g == 'anim']; STATIC = [s for s, g in tiles['grp'] if g == 'static']
    check(f'{len(STYLES)} style tiles with pictures, 6 shown, no labels on them', tiles['n'] == len(STYLES) and tiles['shown'] == 6 and tiles['svg'] >= len(STYLES) and tiles['guides'] == 0, str({k: v for k, v in tiles.items() if k != 'grp'}))
    check('two tabs: แบบนิ่ง and แบบเคลื่อนไหว', [t[:2] for t in tiles['tabs']] == [['static', 'แบบนิ่ง'], ['anim', 'แบบเคลื่อนไหว']], str(tiles['tabs']))
    check(f'the moving tab holds exactly the {len(movers)} styles that move on the OBS page; the other {len(STATIC)} are in แบบนิ่ง', sorted(ANIM) == sorted(movers) and len(STATIC) + len(ANIM) == len(STYLES), f'{sorted(set(ANIM) ^ set(movers))}')
    check('all 10 new light styles are in แบบเคลื่อนไหว', all(s in ANIM for s in ('neonsign', 'neonalley', 'marquee', 'fluoro', 'rgbstrip', 'cctv', 'ember', 'firefly', 'server', 'lightrail')))
    ta = cp.evaluate("document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('#mkStyleGrid')).length")
    check('style tiles: nothing moves in the small pictures (patterns and label lights)', ta == 0, str(ta))
    cp.click('[data-mk-stab="static"]'); cp.wait_for_timeout(250)
    NS = -(-len(STATIC) // 6)
    pages = cp.evaluate("document.querySelectorAll('#mkPager .pi-page-btn').length")
    cp.evaluate("s=>document.querySelector(s).click()", '#mkPager [data-mk-goto="3"]'); cp.wait_for_timeout(300)
    check(f'แบบนิ่ง: {NS} pages, page 4 shows its styles 19–24 in order', pages == NS and cp.evaluate(SHOWN) == STATIC[18:24], f'{pages} {cp.evaluate(SHOWN)}')
    cp.evaluate("s=>document.querySelector(s).click()", f'#mkPager [data-mk-goto="{NS - 1}"]'); cp.wait_for_timeout(300)
    check(f'แบบนิ่ง: the last page ({NS}) shows the last still styles', cp.evaluate(SHOWN) == STATIC[(NS - 1) * 6:], str(cp.evaluate(SHOWN)))
    cp.click('[data-mk-stab="anim"]'); cp.wait_for_timeout(300)
    NA = -(-len(ANIM) // 6)
    st = cp.evaluate("[document.querySelectorAll('#mkPager .pi-page-btn').length, document.querySelector('[data-mk-stab=\"anim\"]').classList.contains('active'), document.querySelector('[data-mk-stab=\"static\"]').classList.contains('active')]")
    check(f'แบบเคลื่อนไหว: its own {NA} pages, page 1 shows its first 6, the tab is marked', st == [NA, True, False] and cp.evaluate(SHOWN) == ANIM[:6], f'{st} {cp.evaluate(SHOWN)}')
    goto(STATIC[7])
    sv = [x for x in layout_widgets() if x['id'] == 'k'][0].get('maskStyle')
    check('picking a still style on its page 2 saves it and keeps แบบนิ่ง page 2 open', sv == STATIC[7] and STATIC[7] in cp.evaluate(SHOWN) and cp.evaluate("document.querySelector('#mkPager .pi-page-btn.active').textContent") == '2' and cp.evaluate("document.querySelector('[data-mk-stab=\"static\"]').classList.contains('active')"), str(sv))
    # the "slow moving patterns" switch: shown only for styles that move, and saved
    goto(movers[0])
    on = cp.evaluate("(()=>{const i=document.getElementById('mkAnim');return i?i.checked:null})()")
    cp.click('label:has(#mkAnim)'); cp.wait_for_timeout(2800)
    sv = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check('moving style: the "slow moving patterns" switch is shown, on by default, and turning it off is saved', on is True and sv.get('maskStyle') == movers[0] and sv.get('maskAnim') is False, f'{on} {sv.get("maskStyle")} {sv.get("maskAnim")}')
    hid = cp.evaluate("(()=>{const r=document.getElementById('mkSpeedRow');return !!r && r.style.display==='none'})()")
    cp.click('label:has(#mkAnim)'); cp.wait_for_timeout(2800)
    sp0 = cp.evaluate("[document.getElementById('mkSpeedRow').style.display, mkSpeed.min, mkSpeed.max, mkSpeed.value, mkSpeedVal.textContent, mkSpeedReset.disabled]")
    check('speed slider: hidden while the switch is off; shown when on, 25-300, starts at 100 %, ↺ off at 100', hid and sp0 == ['', '25', '300', '100', '100%', True], f'{hid} {sp0}')
    cp.evaluate("(()=>{const e=document.getElementById('mkSpeed');e.value=180;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))})()"); cp.wait_for_timeout(2800)
    sv = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check('moving the speed slider saves it and turns the ↺ on', sv.get('maskAnimSpeed') == 180 and cp.evaluate("mkSpeedVal.textContent") == '180%' and cp.evaluate("!mkSpeedReset.disabled"), str(sv.get('maskAnimSpeed')))
    cp.click('#mkSpeedReset'); cp.wait_for_timeout(2800)
    sv = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check('↺ puts the speed back to the style default', 'maskAnimSpeed' not in sv and cp.evaluate("mkSpeed.value") == '100', str(sv.get('maskAnimSpeed')))
    check('after picking a moving style the แบบเคลื่อนไหว tab stays open', cp.evaluate("document.querySelector('[data-mk-stab=\"anim\"]').classList.contains('active')"))
    goto('neon')
    check('a style without moving patterns: no switch', cp.evaluate("!document.getElementById('mkAnim')"))
    # background picture in the Composer: browse a file, zoom, X / Y, saved; remove goes back to the style
    opn('bg')
    hint = cp.evaluate("[!!document.getElementById('mkBgPick'), !document.getElementById('mkBgZoom'), (document.querySelector('[data-mk-sec=\"bg\"] .mk-acc-sum')||{}).textContent]")
    with cp.expect_file_chooser() as fc: cp.click('#mkBgPick')
    fc.value.set_files(str(BGPNG)); cp.wait_for_timeout(3200)
    kw = [x for x in layout_widgets() if x['id'] == 'k'][0]
    ok_pick = str(kw.get('maskBgImg', '')).startswith('/playroom-media/') and kw.get('maskBgW') == 800 and kw.get('maskBgH') == 400 and kw.get('maskBgZoom') == 100
    check('browse a picture: stored, its size kept, zoom 100%, shown on the editor canvas', hint[0] and hint[1] and ok_pick and cp.evaluate("!!document.querySelector('#composerCanvasStage .mk-bg-img')"), str((hint, {k: v for k, v in kw.items() if k.startswith('maskBg')})))
    for sid, val in (('mkBgZoom', 250), ('mkBgX', 0), ('mkBgY', 1000)):
        cp.evaluate("([i,v])=>{const e=document.getElementById(i);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}", [sid, val])
    cp.wait_for_timeout(2800)
    kw = [x for x in layout_widgets() if x['id'] == 'k'][0]
    zv = cp.evaluate("document.getElementById('mkBgZoomVal').textContent")
    check('zoom and X / Y sliders are saved', kw.get('maskBgZoom') == 250 and kw.get('maskBgX') == 0 and kw.get('maskBgY') == 1000 and zv == '250%', str((zv, {k: v for k, v in kw.items() if k.startswith('maskBg')})))
    cp.click('#mkBgClear'); cp.wait_for_timeout(2800)
    kw = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check("remove picture: back to the style's own background", not any(k.startswith('maskBg') for k in kw) and cp.evaluate("!document.querySelector('#composerCanvasStage .mk-bg-img')"), str([k for k in kw if k.startswith('maskBg')]))
    opn('style')
    cp.evaluate("s=>document.querySelector(s).click()", '#mkPager [data-mk-goto="0"]'); cp.wait_for_timeout(300)
    sp = cp.evaluate("[...document.querySelectorAll('.mk-space code')].map(c=>c.textContent.replace(/\\s+/g,' '))")
    check('slot numbers shown', len(sp) == 4 and sp[0] == 'x 28 y 28 · 1440 × 810' and sp[1] == 'x 1514 y 674 · 360 × 360', str(sp))
    cp.click('[data-mk-style="neon"]'); cp.wait_for_timeout(500)
    opn('layout')
    cp.select_option('#mkSide', 'left'); cp.wait_for_timeout(400)
    cp.select_option('#mkGame', '4:3'); cp.wait_for_timeout(400)
    cp.select_option('#mkCam', '16:9'); cp.wait_for_timeout(400)
    g, _, c = geo('left', '4:3', '16:9')
    sp = cp.evaluate("[...document.querySelectorAll('.mk-space code')].map(c=>c.textContent.replace(/\\s+/g,' '))")
    check('slot numbers follow the layout', sp[:2] == [f"x {g['x']} y {g['y']} · {g['w']} × {g['h']}", f"x {c['x']} y {c['y']} · {c['w']} × {c['h']}"], str(sp[:2]))
    cp.locator('label:has(#mkCamOn)').click(); cp.wait_for_timeout(500)
    sp = cp.evaluate("[...document.querySelectorAll('.mk-space code')].map(c=>c.textContent.replace(/\\s+/g,' '))")
    gl = cp.evaluate("[...document.querySelectorAll('#widget-k .mk-guide text')].map(t=>t.textContent)")
    check('webcam off: camera row hidden, no camera slot, chat area runs to the bottom',
          cp.evaluate("getComputedStyle(document.getElementById('mkCamRow')).display==='none'") and len(sp) == 2 and sp[1].endswith('× 888') and not any('กล้อง' in x for x in gl), str((sp, gl)))
    cp.wait_for_timeout(2500)
    check('webcam switch saved', [x for x in layout_widgets() if x['id'] == 'k'][0].get('maskCamOn') is False)
    cp.locator('label:has(#mkCamOn)').click(); cp.wait_for_timeout(500)
    check('webcam back on: camera row and slot back', cp.evaluate("getComputedStyle(document.getElementById('mkCamRow')).display!=='none'") and cp.evaluate("document.querySelectorAll('.mk-space code').length") == 3)
    # owner: a switch to hide the editor guides (dashed chat / widget box, game and camera labels); OBS never shows them
    gd0 = cp.evaluate("[!!document.getElementById('mkGuides'), document.getElementById('mkGuides')?.checked, document.querySelectorAll('#widget-k .mk-guide text').length]")
    cp.locator('label:has(#mkGuides)').click(); cp.wait_for_timeout(2800)
    gd1 = [cp.evaluate("document.querySelectorAll('#widget-k .mk-guide').length"), [x for x in layout_widgets() if x['id'] == 'k'][0].get('maskGuides')]
    cp.locator('label:has(#mkGuides)').click(); cp.wait_for_timeout(2800)
    gd2 = [cp.evaluate("document.querySelectorAll('#widget-k .mk-guide text').length"), 'maskGuides' in [x for x in layout_widgets() if x['id'] == 'k'][0]]
    check('"แสดงกรอบช่วยจัดวางในแคนวาส": on by default; off removes the guides from the canvas and is saved; on brings them back',
          gd0[0] and gd0[1] and gd0[2] >= 3 and gd1 == [0, False] and gd2[0] == gd0[2] and gd2[1] is False, f'{gd0} {gd1} {gd2}')
    opn('badge')
    cp.fill('#mkBadgeText', 'ทดสอบป้าย'); cp.dispatch_event('#mkBadgeText', 'change'); cp.wait_for_timeout(400)
    check('typed label shows on the canvas', cp.evaluate("document.querySelector('#widget-k .mk-badge text').textContent") == 'ทดสอบป้าย')
    cp.evaluate("(()=>{const e=document.getElementById('mkBadgeX');e.value=250;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(400)
    check('X slider shows its value', cp.evaluate("document.getElementById('mkBadgeX').parentElement.querySelector('.cwc-slider-val').textContent") == '25.0%')
    check('the label box takes long text (up to 80 letters)', cp.evaluate("document.getElementById('mkBadgeText').maxLength") == 80)
    cp.locator('label:has(#mkBadgeMarquee)').click(); cp.wait_for_timeout(2800)
    check('the "long text scrolls slowly" switch is saved', [x for x in layout_widgets() if x['id'] == 'k'][0].get('maskBadgeMarquee') is False)
    def pick_style(sid):
        opn('style'); goto(sid)
    st_before = [x for x in layout_widgets() if x['id'] == 'k'][0].get('maskStyle')
    pick_style('rpg'); opn('badge')
    st_now = [x for x in layout_widgets() if x['id'] == 'k'][0].get('maskStyle')
    if st_now == 'rpg':
        inp = cp.evaluate("[...document.querySelectorAll('#mkWords [data-mk-word]')].map(i=>[i.dataset.mkWord,i.value])")
        cp.fill('[data-mk-word="rpgChat"]', 'แชทสด'); cp.dispatch_event('[data-mk-word="rpgChat"]', 'change'); cp.wait_for_timeout(2800)
        w = [x for x in layout_widgets() if x['id'] == 'k'][0]
        cvw = cp.evaluate("[...document.querySelectorAll('#widget-k .mk-svg text')].map(t=>t.textContent)")
        check("RPG style: the chat box word is in the label card; typing changes the canvas and is saved", inp == [['rpgChat', 'COMMENT']] and (w.get('maskWords') or {}).get('rpgChat') == 'แชทสด' and 'แชทสด' in cvw and 'COMMENT' not in cvw, str((inp, w.get('maskWords'), cvw[:5])))
        cp.click('[data-mk-word-reset="rpgChat"]'); cp.wait_for_timeout(2800)
        check('↺ brings the style word back', 'rpgChat' not in ([x for x in layout_widgets() if x['id'] == 'k'][0].get('maskWords') or {}) and cp.evaluate("document.querySelector('[data-mk-word=\"rpgChat\"]').value") == 'COMMENT')
    else:
        check(f'(style is {st_now}, expected rpg for the words step)', False)
    pick_style(st_before); opn('badge')
    opn('icons')
    cp.click('#mkIcons [data-mk-icon="game"]'); cp.wait_for_timeout(500)
    cp.click('[data-mk-tab="deco"]'); cp.wait_for_timeout(200)
    cp.click('#mkIcons [data-mk-icon="heart"]'); cp.wait_for_timeout(500)
    rows = cp.evaluate("document.querySelectorAll('#mkIconPicked [data-mk-pick]').length")
    check('icons card stays open and on its group after a redraw', cp.evaluate("document.querySelector('[data-mk-sec=\"icons\"]').classList.contains('open') && document.querySelector('#mkIconTabs .mk-tab.active').dataset.mkTab==='deco'"))
    check('the last added icon is the one being moved', cp.evaluate("document.querySelector('#mkIconPicked .mk-pick.active').dataset.mkPick") == 'heart' and cp.evaluate("document.getElementById('mkIconY').dataset.mkK") == 'heart')
    check('ticked icons marked, listed under "added", drawn on the canvas', rows == 2 and cp.evaluate("document.querySelectorAll('#mkIcons .mk-icon-chip.active').length") == 2 and cp.evaluate("document.querySelectorAll('#widget-k .mk-icon').length") == 2, str(rows))
    cp.evaluate("(()=>{const e=document.getElementById('mkIconY');e.value=123;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()")
    cp.fill('#mkIconColor', '#00aaff'); cp.dispatch_event('#mkIconColor', 'change'); cp.wait_for_timeout(600)
    cp.fill('#mkIconOwnColor', '#ff3300'); cp.dispatch_event('#mkIconOwnColor', 'change'); cp.wait_for_timeout(600)
    own = cp.evaluate("Object.fromEntries([...document.querySelectorAll('#widget-k .mk-icon')].map(g=>[g.dataset.mkIcon,g.querySelector('path').getAttribute('fill')]))")
    check("'this icon's colour' changes only the icon being moved; its ↺ becomes available", own == {'game': '#00aaff', 'heart': '#ff3300'} and cp.evaluate("!document.getElementById('mkIconOwnReset').disabled")
          and cp.evaluate("document.querySelector('#mkIconPicked [data-mk-pick=\"heart\"] path').getAttribute('fill')") == '#ff3300', str(own))
    cp.evaluate("(()=>{const e=document.getElementById('mkIconSize');e.value=80;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()")
    cp.click('#mkIconPicked [data-mk-pick="game"]'); cp.wait_for_timeout(500)
    cp.click('#mkIconDel'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    sv = {k: w.get(k) for k in ('maskBadgeText', 'maskBadgeX', 'maskIconColor', 'maskIconSize')}
    check('label and icon settings saved', sv == {'maskBadgeText': 'ทดสอบป้าย', 'maskBadgeX': 250, 'maskIconColor': '#00aaff', 'maskIconSize': 80}
          and list((w.get('maskIcons') or {}).keys()) == ['heart'] and w['maskIcons']['heart']['y'] == 123 and w['maskIcons']['heart'].get('color') == '#ff3300', str((sv, w.get('maskIcons'))))
    cp.click('#mkIconOwnReset'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check("↺ puts the icon back on the shared colour", 'color' not in w['maskIcons']['heart'] and cp.evaluate("document.querySelector('#widget-k .mk-icon[data-mk-icon=\"heart\"] path').getAttribute('fill')") == '#00aaff', str(w['maskIcons']))
    # icon caption and the text look
    check('caption box and side buttons for the icon being moved; no caption look yet',
          cp.evaluate("!!document.getElementById('mkIconText') && document.querySelectorAll('#mkIconPos [data-mk-pos]').length===4 && !document.getElementById('mkTTxt')"))
    cp.fill('#mkIconText', 'ชอบกดหัวใจ'); cp.dispatch_event('#mkIconText', 'change'); cp.wait_for_timeout(600)
    check('typed caption shows beside the icon on the canvas, and its look controls appear open',
          cp.evaluate("(document.querySelector('#widget-k .mk-icon[data-mk-icon=\"heart\"] text')||{}).textContent") == 'ชอบกดหัวใจ' and cp.evaluate("!!document.getElementById('mkTTxt') && document.getElementById('mkTTxtWrap').style.display===''"))
    cp.click('#mkTTxtBtn'); cp.wait_for_timeout(200)
    shut = cp.evaluate("document.getElementById('mkTTxtWrap').style.display")
    cp.click('#mkTTxtBtn'); cp.wait_for_timeout(200)
    check('the caption look folds and unfolds', shut == 'none' and cp.evaluate("document.getElementById('mkTTxtWrap').style.display") == '', shut)
    # v3.150: this icon's own caption look, apart from the shared one and from the icon's colour
    cp.click('#mkI1Btn'); cp.wait_for_timeout(200)
    cp.select_option('#mkI1Font', 'Bungee'); cp.wait_for_timeout(300)
    cp.fill('#mkI1Color', '#123456'); cp.dispatch_event('#mkI1Color', 'change'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]; hq = w['maskIcons']['heart']
    cap = cp.evaluate("(()=>{const g=document.querySelector('#widget-k .mk-icon[data-mk-icon=\"heart\"]');const t=g.querySelector('text');return [t.getAttribute('font-family'),t.getAttribute('fill'),g.querySelector('path').getAttribute('fill')]})()")
    check("one icon's caption gets its own font and colour; the icon keeps its colour", hq.get('tOwn') is True and hq.get('tFont') == 'Bungee' and hq.get('tColor') == '#123456'
          and cap[0].startswith("'Bungee'") and cap[1] == '#123456' and cap[2] != '#123456', str((hq, cap)))
    cp.click('#mkI1Reset'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]; hq = w['maskIcons']['heart']
    check("↺ puts the caption back on the shared look", not any(k.startswith('t') and k != 'text' for k in hq), str(hq))
    cp.click('#mkIconPos [data-mk-pos="top"]'); cp.wait_for_timeout(400)
    check('side button puts the caption above the icon', cp.evaluate("(()=>{const g=document.querySelector('#widget-k .mk-icon[data-mk-icon=\"heart\"]');return g.querySelector('text').getBoundingClientRect().bottom<=g.querySelector('path').getBoundingClientRect().top && document.querySelector('#mkIconPos .mk-seg-btn.active').dataset.mkPos==='top'})()"))
    fg = cp.evaluate("[...document.querySelectorAll('#mkTFont optgroup')].map(g=>[...g.children].map(x=>x.value))")
    check('font list: Thai and general fonts, then English gaming fonts', len(fg) == 2 and 'Kanit' in fg[0] and 'Sarabun' in fg[0] and all(f in fg[1] for f in ('Orbitron', 'Audiowide', 'Russo One', 'Bungee', 'Black Ops One', 'Teko', 'Rajdhani', 'Exo 2')), str(fg)[:300])
    cp.select_option('#mkTFont', 'Orbitron'); cp.wait_for_timeout(300)
    cp.locator('label:has(#mkTStroke)').click(); cp.wait_for_timeout(300)
    cp.evaluate("(()=>{const e=document.getElementById('mkTSize');e.value=60;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(300)
    opn('badge')
    cp.select_option('#mkBFont', 'Bungee'); cp.wait_for_timeout(300)
    cp.locator('label:has(#mkBShadow)').click(); cp.wait_for_timeout(300)
    cp.fill('#mkBColor', '#ff8800'); cp.dispatch_event('#mkBColor', 'change'); cp.wait_for_timeout(400)
    bt = cp.evaluate("(()=>{const t=document.querySelector('#widget-k .mk-badge text');return {ff:t.getAttribute('font-family'),fill:t.getAttribute('fill'),f:t.getAttribute('filter')}})()")
    check("label on the canvas takes the chosen font, colour and shadow", 'Bungee' in bt['ff'] and bt['fill'] == '#ff8800' and (bt['f'] or '').startswith('url(#'), str(bt))
    # v3.150: the label box shows the real words; emptying it saves an empty plate; "คำเดิม" brings the style's word back
    cp.fill('#mkBadgeText', ''); cp.dispatch_event('#mkBadgeText', 'change'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check('emptying the label saves an empty plate', w.get('maskBadgeBlank') is True and w.get('maskBadgeText') == '' and cp.evaluate("document.querySelector('#widget-k .mk-badge text').textContent") == '', str((w.get('maskBadgeText'), w.get('maskBadgeBlank'))))
    cp.click('#mkBadgeTextReset'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    bv = cp.evaluate("[document.getElementById('mkBadgeText').value, document.querySelector('#widget-k .mk-badge text').textContent]")
    check("คำเดิม brings the style's word back, shown in the box", 'maskBadgeText' not in w and 'maskBadgeBlank' not in w and bv[0] and bv[0] == bv[1], str((w.get('maskBadgeText'), bv)))
    # v3.150: chat area height and place
    opn('layout')
    hidden = cp.evaluate("getComputedStyle(document.getElementById('mkChatYRow')).display")
    cp.evaluate("(()=>{const e=document.getElementById('mkChatH');e.value=40;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(300)
    cp.evaluate("(()=>{const e=document.getElementById('mkChatY');e.value=800;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    sp = cp.evaluate("BP3MaskSpaces('k')")
    check('chat height and place sliders save; the place slider shows only for a shorter chat area', hidden == 'none' and w.get('maskChatH') == 40 and w.get('maskChatY') == 800
          and cp.evaluate("getComputedStyle(document.getElementById('mkChatYRow')).display") != 'none', str((hidden, w.get('maskChatH'), w.get('maskChatY'), sp)))
    cp.click('#mkChatReset'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check('↺ makes the chat area full height again', 'maskChatH' not in w and 'maskChatY' not in w and BP3sp_full(cp, sp), str(cp.evaluate("BP3MaskSpaces('k')")))
    cp.wait_for_timeout(2500)
    opn('badge')
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    sv = {k: w.get(k) for k in ('maskITFont', 'maskITStroke', 'maskITSize', 'maskBadgeFont', 'maskBadgeShadow', 'maskBadgeColor')}
    check('caption and text look saved', sv == {'maskITFont': 'Orbitron', 'maskITStroke': True, 'maskITSize': 60, 'maskBadgeFont': 'Bungee', 'maskBadgeShadow': True, 'maskBadgeColor': '#ff8800'}
          and w['maskIcons']['heart'].get('text') == 'ชอบกดหัวใจ' and w['maskIcons']['heart'].get('pos') == 'top', str((sv, w.get('maskIcons'))))
    cp.click('#mkBColorReset'); cp.wait_for_timeout(300)
    cp.select_option('#mkBFont', ''); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check("↺ and the style's own font give the label back its style look", 'maskBadgeColor' not in w and 'maskBadgeFont' not in w
          and 'Bungee' not in (cp.evaluate("document.querySelector('#widget-k .mk-badge text').getAttribute('font-family')") or ''), str({k: w.get(k) for k in ('maskBadgeColor', 'maskBadgeFont')}))
    opn('badge')
    cp.click('#mkBadgeReset'); cp.wait_for_timeout(2800)
    check('↺ puts the label back', [x for x in layout_widgets() if x['id'] == 'k'][0].get('maskBadgeX') is None)
    cp.locator('label:has(#mkBadgeOn)').click(); cp.wait_for_timeout(500)
    check('label switch hides the label and its settings', cp.evaluate("getComputedStyle(document.getElementById('mkBadgeBox')).display==='none' && !document.querySelector('#widget-k .mk-badge')"))
    cp.locator('label:has(#mkBadgeOn)').click(); cp.wait_for_timeout(500)
    opn('tone')
    cp.click('#mkTones [data-mk-tone="2"]'); cp.wait_for_timeout(500)
    check('chosen tone is marked', cp.evaluate("document.querySelector('#mkTones [data-mk-tone=\"2\"]').classList.contains('active')"))
    cp.fill('#mkBase', '#221133'); cp.dispatch_event('#mkBase', 'change'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    sv = {k: w.get(k) for k in ('maskStyle', 'maskSide', 'maskGame', 'maskCam', 'maskBase', 'maskCamOn')}
    check('style and layout saved', sv == {'maskStyle': 'neon', 'maskSide': 'left', 'maskGame': '4:3', 'maskCam': '16:9', 'maskBase': '#221133', 'maskCamOn': True}, str(sv))
    check('tone saved', bool(w.get('maskA1')) and bool(w.get('maskA2')), str((w.get('maskA1'), w.get('maskA2'))))
    opn('tone')
    cp.click('#mkResetTone'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check('↺ goes back to the style colours', not any(w.get(k) for k in ('maskA1', 'maskA2', 'maskBase')), str({k: w.get(k) for k in ('maskA1', 'maskA2', 'maskBase')}))
    opn('style')
    cp.click('[data-mk-style="pastel"]'); cp.wait_for_timeout(300)
    opn('tone')
    cp.fill('#mkBase', '#001122'); cp.dispatch_event('#mkBase', 'change'); cp.wait_for_timeout(300)
    opn('style')
    cp.evaluate("s=>document.querySelector(s).click()", '#mkPager [data-mk-goto="1"]'); cp.wait_for_timeout(300)
    cp.click('[data-mk-style="washi"]'); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check('a new style brings its own frame colour', w.get('maskStyle') == 'washi' and not w.get('maskBase'), str(w.get('maskBase')))
    # switching the app to English never changes the owner's own words (even ones the dictionary knows)
    opn('icons')
    cp.fill('#mkIconText', 'กดติดตาม'); cp.dispatch_event('#mkIconText', 'change'); cp.wait_for_timeout(300)
    opn('badge')
    cp.fill('#mkBadgeText', 'กดติดตาม'); cp.dispatch_event('#mkBadgeText', 'change'); cp.wait_for_timeout(300)
    cp.evaluate("BP3I18N.setLang('en')"); cp.wait_for_timeout(1200)
    vals = cp.evaluate("[document.getElementById('mkBadgeText').value, document.querySelector('#widget-k .mk-badge text').textContent]")
    opn('icons'); cp.wait_for_timeout(300)
    vals += cp.evaluate("[document.getElementById('mkIconText').value, document.getElementById('mkIconText').placeholder]")
    cp.evaluate("BP3I18N.setLang('th')"); cp.wait_for_timeout(2800)
    w = [x for x in layout_widgets() if x['id'] == 'k'][0]
    check("English mode keeps the owner's typed label and caption as typed (the hint still turns English)",
          vals[:3] == ['กดติดตาม'] * 3 and not re.search('[฀-๿]', vals[3]) and w.get('maskBadgeText') == 'กดติดตาม' and w['maskIcons']['heart'].get('text') == 'กดติดตาม', str((vals, w.get('maskBadgeText'))))
    cp.evaluate("ComposerStudio.addWidget('mask')"); cp.wait_for_timeout(2800)
    ws = layout_widgets(); new = [x for x in ws if x['type'] == 'mask' and x['id'] != 'k']
    zs = {x['id']: x.get('z') for x in ws}
    check('a new MASK covers the screen and goes to the bottom layer',
          len(new) == 1 and new[0].get('width') == 1920 and new[0].get('height') == 1080 and new[0].get('z') == 1 and all(z > 1 for i, z in zs.items() if i != new[0]['id']), str(zs))
    check('no page errors', not errors, '; '.join(errors[:3]))
    br.close()
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED'); os._exit(0 if all(res) else 1)
