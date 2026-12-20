"""Input Display controller skins and the background switch (after v3.152).
- 20 controller skins, each with its own colour sets, draw a pattern on the Xbox, PlayStation and arcade body
- the pattern stays inside the picture, pressed buttons take the pressed colour, the same picture every time, nothing moves
- classic colours: Xbox A green / B red / X blue / Y yellow, PlayStation cross blue / circle red / square pink / triangle green
- "แสดงฉากหลัง" off: no background panel and no skin pieces around it (wings, ears, halo...), only the keys / mouse / controller
- settings: the controller skins are listed only on the controller layout, colour sets saved, the switch saves, English
usage: python tests/verify_input_display_pad_skins.py [screenshot folder]"""
import json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
import input_monitor as IM
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-padskins-'))
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else tmp
SHOTS.mkdir(parents=True, exist_ok=True)
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
M = IM.monitor
def ensure():
    if not (M._send_thread and M._send_thread.is_alive()):
        M._stop.clear(); M._send_thread = threading.Thread(target=M._sender, daemon=True); M._send_thread.start()
M._ensure_running = ensure
PAD = {'kind': 'xbox', 'b': ['A', 'RB', 'UP'], 'lt': 0.0, 'rt': 0.7, 'lx': 0.6, 'ly': -0.4, 'rx': 0.0, 'ry': 0.0}
def fake(keys=(), pad=None):
    with M.lock:
        M.down = set(keys); M.mdown = set(); M.wheel = 0
        M.pads = {'x0': pad} if pad else {}; M.pad_last = 'x0' if pad else None; M.pad = pad
        M.pad_list = [{'id': 'x0', 'name': 'Xbox', 'kind': 'xbox'}] if pad else []
    M._push()
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
def save(widgets):
    launch_dev._LAYOUT_CACHE = None
    launch_dev.save_layout({'activePageId': 'p', 'pages': [{'id': 'p', 'name': 'p', 'widgets': widgets}]})
def layout_widgets():
    return json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets']
SKINS = {'pk_camo': ['forest', 'desert', 'urban', 'snow'], 'pk_denim': ['indigo', 'washed', 'black'], 'pk_clear': ['smoke', 'atomic', 'ice'],
         'pk_twotone': ['candy', 'lemon', 'mono'], 'pk_grip': ['graphite', 'sport', 'army'], 'pk_marble': ['carrara', 'noir', 'jade'],
         'pk_galaxy': ['nebula', 'cosmic', 'deep'], 'pk_wood': ['oak', 'walnut', 'birch'], 'pk_sakura': ['sweet', 'night', 'matcha'],
         'pk_flame': ['fire', 'plasma', 'ghost'], 'pk_topo': ['sand', 'night', 'forest'], 'pk_hex': ['honey', 'tech', 'shield'],
         'pk_classic': ['black', 'white', 'grey'], 'pk_chrome': ['silver', 'gold', 'rose'], 'pk_splash': ['party', 'citrus', 'ink'],
         'pk_tiger': ['bengal', 'white', 'neon'], 'pk_glitch': ['rgb', 'matrix', 'vapor'], 'pk_aurora': ['north', 'dusk', 'candy'],
         'pk_comic': ['pop', 'sky', 'manga'], 'pk_leather': ['vintage', 'sport', 'cream']}
W = lambda i, x, y, w, h, **k: {'id': i, 'type': 'input_display', 'x': x, 'y': y, 'width': w, 'height': h, **k}
INSIDE = """h => { const s = h.querySelector('svg.id-svg'), vb = s.viewBox.baseVal, b = s.getBBox();
  return [b.x >= vb.x - 0.6, b.y >= vb.y - 0.6, b.x + b.width <= vb.x + vb.width + 0.6, b.y + b.height <= vb.y + vb.height + 0.6].every(Boolean) }"""
rgb = lambda h: 'rgb(%d, %d, %d)' % tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    main = ctx.new_page(); main.goto(B + '/index.html'); main.wait_for_function("typeof openToolWindow==='function'")   # the OBS page shows only while the app is open
    # ── OBS page: every colour set on Xbox and PlayStation, the first on the arcade stick ──
    ws = []
    for n, (sk, vs) in enumerate(SKINS.items()):
        for j, v in enumerate(vs):
            ws += [W(f'{sk}.{v}.xbox', j * 230, n * 52, 110, 50, idStyle=sk, idVar=v, idLayout='pad', idPad='xbox'),
                   W(f'{sk}.{v}.ps', j * 230 + 112, n * 52, 110, 50, idStyle=sk, idVar=v, idLayout='pad', idPad='ps')]
        ws.append(W(f'{sk}.arc', 940, n * 52, 110, 50, idStyle=sk, idLayout='pad', idPad='arcade'))
    ws += [W('nl.xbox', 1100, 0, 200, 130, idStyle='pk_classic', idLayout='pad', idPad='xbox', idPadLab=False),
           W('nl.ps', 1310, 0, 200, 130, idStyle='pk_classic', idLayout='pad', idPad='ps', idPadLab=False),
           W('off.kb', 1100, 150, 300, 110, idStyle='sk_cat', idBgOn=False), W('on.kb', 1420, 150, 300, 110, idStyle='sk_cat'),
           W('off.pad', 1100, 280, 200, 130, idStyle='pk_camo', idLayout='pad', idPad='xbox', idBgOn=False),
           W('off.plain', 1310, 280, 200, 130, idStyle='dark', idLayout='pad', idPad='ps', idBgOn=False),
           W('plain.pad', 1520, 280, 200, 130, idStyle='dark', idLayout='pad', idPad='xbox'),
           W('off.angel', 1100, 430, 200, 130, idStyle='sk_angel', idLayout='pad', idPad='xbox', idBgOn=False),
           W('on.angel', 1310, 430, 200, 130, idStyle='sk_angel', idLayout='pad', idPad='xbox')]
    save(ws)
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function(f"document.querySelectorAll('.id-host').length==={len(ws)}", timeout=30000)
    for _ in range(4): fake(keys=['W'], pad=PAD); o.wait_for_timeout(250)
    info = o.evaluate("""INSIDE => { const inside = eval(INSIDE); return [...document.querySelectorAll('.id-host')].map(h => ({ id: h.dataset.idW, cls: h.className,
        inside: inside(h), bg: h.style.getPropertyValue('--id-bg'), body: h.style.getPropertyValue('--id-body'), d1: h.style.getPropertyValue('--id-d1'), acc: h.style.getPropertyValue('--id-acc'),
        skin: h.querySelectorAll('.id-pskin').length, deco: h.querySelectorAll('.id-pskin [clip-path] > *').length, idbg: h.querySelectorAll('.id-bg').length,
        onFill: [...h.querySelectorAll('g.id-k.on > .id-cap')].map(c => getComputedStyle(c).fill), svgN: h.querySelectorAll('svg *').length })) }""", INSIDE)
    by = {x['id']: x for x in info}
    sets = [x for x in info if x['id'].startswith('pk_') and not x['id'].endswith('.arc')]
    total = sum(len(v) for v in SKINS.values())
    check(f'{total} colour sets of 20 controller skins draw on the Xbox and PlayStation pad with their pattern',
          len(sets) == total * 2 and all(x['skin'] == 1 and x['deco'] >= 1 and f"id-pk-" in x['cls'] for x in sets), f"{len(sets)} {[x['id'] for x in sets if x['skin'] != 1 or x['deco'] < 1][:5]}")
    arcs = [x for x in info if x['id'].endswith('.arc')]
    check('the 20 skins on the arcade stick too', len(arcs) == 20 and all(x['skin'] == 1 and x['deco'] >= 1 for x in arcs), str([x['id'] for x in arcs if x['skin'] != 1][:5]))
    looks = {}
    for x in sets: looks.setdefault(x['id'].split('.')[0], set()).add((x['bg'], x['body'], x['d1'], x['acc']))
    check('every colour set of a skin has its own colours', all(len(v) == len(SKINS[k]) for k, v in looks.items()), str({k: len(v) for k, v in looks.items() if len(v) != len(SKINS[k])}))
    pats = o.evaluate("""() => { const m = {}; document.querySelectorAll('.id-host').forEach(h => { const id = h.dataset.idW; if (!/^pk_.*\\.xbox$/.test(id)) return;
        const s = id.split('.')[0]; if (m[s]) return; m[s] = [...h.querySelectorAll('.id-pskin [clip-path] > *')].map(e => e.tagName + (e.getAttribute('d') || '').slice(0, 12)).join(',') }); return m }""")
    check('20 different patterns', len(set(pats.values())) == 20, str(len(set(pats.values()))))
    out = [x['id'] for x in info if not x['inside']]
    check('every pattern sits inside the picture: nothing cut off', not out, str(out[:40]))
    bad = [x['id'] for x in info if x['onFill'] and any(f != rgb(x['acc']) for f in x['onFill'])]
    check('pressed buttons take the pressed colour on every skin', not bad and all(x['onFill'] for x in sets), str(bad[:6]))
    fc = o.evaluate("""() => { const g = (w, k, sel) => { const e = document.querySelector('.id-host[data-id-w="' + w + '"] g.id-k[data-pk="' + k + '"] > ' + sel); return e ? getComputedStyle(e).fill : '' };
        return { xb: ['B', 'X', 'Y'].map(k => g('pk_classic.black.xbox', k, '.id-lab')), ps: ['B', 'X', 'Y'].map(k => g('pk_classic.black.ps', k, '.id-lab')),
                 nlx: ['B', 'X', 'Y'].map(k => g('nl.xbox', k, '.id-cap')), nlp: ['B', 'X', 'Y'].map(k => g('nl.ps', k, '.id-cap')),
                 aOn: g('pk_classic.black.xbox', 'A', '.id-cap'), plain: g('plain.pad', 'B', '.id-lab') } }""")
    check('classic colours: Xbox B red, X blue, Y yellow; PlayStation circle red, square pink, triangle green; also with letters hidden',
          fc['xb'] == [rgb('#f87171'), rgb('#60a5fa'), rgb('#facc15')] and fc['ps'] == [rgb('#ff6b7a'), rgb('#f49ad8'), rgb('#4fe0a6')]
          and fc['nlx'] == fc['xb'] and fc['nlp'] == fc['ps'] and fc['aOn'] == rgb(by['pk_classic.black.xbox']['acc']) and fc['plain'] not in fc['xb'], str(fc))
    vb = o.evaluate("""() => Object.fromEntries(['off.kb', 'on.kb', 'off.pad', 'off.plain'].map(i => { const h = document.querySelector('.id-host[data-id-w="' + i + '"]'), v = h.querySelector('svg').viewBox.baseVal;
        return [i, [v.y, v.height, h.querySelectorAll('.id-bg').length, h.querySelectorAll('svg > path:not(.id-bg), svg > g:not(.id-k):not(.id-pad):not(.id-move)').length]] }))""")
    ang = o.evaluate("""() => Object.fromEntries(['off.angel', 'on.angel'].map(i => { const h = document.querySelector('.id-host[data-id-w="' + i + '"]');
        return [i, { bg: h.querySelectorAll('.id-bg').length, halo: h.querySelectorAll('svg > ellipse').length, wings: [...h.querySelectorAll('svg > g')].filter(g => (g.getAttribute('style') || '').includes('--id-d1')).length }] }))""")
    check('background off: no panel and no cat ears on the keyboard, no wings or halo on the controller, the picture shrinks to the device',
          vb['off.kb'][2] == 0 and vb['on.kb'][2] >= 1 and vb['off.kb'][3] < vb['on.kb'][3] and vb['off.kb'][1] < vb['on.kb'][1] and 'id-sk-cat' in by['off.kb']['cls']
          and ang['off.angel'] == {'bg': 0, 'halo': 0, 'wings': 0} and ang['on.angel']['bg'] >= 1 and ang['on.angel']['halo'] == 1 and ang['on.angel']['wings'] >= 1, f'{vb} {ang}')
    check('background off on a controller: no panel, the controller and its skin stay', by['off.pad']['idbg'] == 0 and by['off.pad']['skin'] == 1 and by['off.plain']['idbg'] == 0 and by['plain.pad']['idbg'] == 1)
    o.evaluate("document.body.style.background = '#6b7280'")
    o.screenshot(path=str(SHOTS / 'pad_skins_obs.png'))
    sig = "h => [...h.querySelectorAll('.id-pskin *')].map(e => (e.getAttribute('d') || '') + (e.getAttribute('cx') || '') + (e.getAttribute('x') || '')).join('|')"
    ids = ['pk_camo.forest.xbox', 'pk_galaxy.nebula.ps', 'pk_splash.party.xbox', 'pk_tiger.bengal.ps']
    same = o.evaluate(f"() => {{ const s = {sig}; return {json.dumps(ids)}.map(i => s(document.querySelector('.id-host[data-id-w=\"' + i + '\"]'))) }}")
    o.close()
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function(f"document.querySelectorAll('.id-host').length==={len(ws)}", timeout=30000)
    again = o.evaluate(f"() => {{ const s = {sig}; return {json.dumps(ids)}.map(i => s(document.querySelector('.id-host[data-id-w=\"' + i + '\"]'))) }}")
    check('camo, stars, splashes and stripes stay in the same place each time', same == again and all(len(x) > 50 for x in same))
    o.wait_for_timeout(2000)
    inf = o.evaluate("[...document.querySelectorAll('.id-host *')].filter(e=>getComputedStyle(e).animationIterationCount==='infinite').length")
    anim = o.evaluate("document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('.id-host')).length")
    check('no never-ending animations, nothing moves while idle', inf == 0 and anim == 0, f'{inf} {anim}')
    o.close()
    # ── a big look at every skin, for the eye ──
    big = []
    for n, sk in enumerate(SKINS):
        big += [W(f'{sk}.X', (n % 5) * 384, (n // 5) * 270, 190, 125, idStyle=sk, idLayout='pad', idPad='xbox'),
                W(f'{sk}.P', (n % 5) * 384 + 192, (n // 5) * 270, 190, 125, idStyle=sk, idLayout='pad', idPad='ps'),
                W(f'{sk}.X2', (n % 5) * 384, (n // 5) * 270 + 130, 190, 125, idStyle=sk, idVar=SKINS[sk][1], idLayout='pad', idPad='xbox'),
                W(f'{sk}.P2', (n % 5) * 384 + 192, (n // 5) * 270 + 130, 190, 125, idStyle=sk, idVar=SKINS[sk][-1], idLayout='pad', idPad='ps', idBgOn=False)]
    save(big)
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function(f"document.querySelectorAll('.id-host').length==={len(big)}", timeout=30000)
    fake(pad={**PAD, 'b': []}); o.wait_for_timeout(1200); o.evaluate("document.body.style.background = '#6b7280'")
    o.screenshot(path=str(SHOTS / 'pad_skins_gallery.png'))
    o.close()
    main.close()
    # ── Composer settings ──
    save([W('w1', 100, 100, 640, 240, idStyle='dark')])
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as inf_: app.evaluate("openToolWindow('composer')")
    cp = inf_.value; cp.wait_for_load_state('domcontentloaded'); cp.set_viewport_size({'width': 1500, 'height': 1000}); cp.wait_for_timeout(2500)
    cp.evaluate("ComposerStudio.selectWidget('w1'); ComposerStudio.openWidgetSettings('w1')"); cp.wait_for_timeout(900)
    def opn(k):
        cp.evaluate("k=>{const s=document.querySelector('[data-id-sec=\"'+k+'\"]');if(!s.classList.contains('open'))s.querySelector('[data-id-acc-sec]').click()}", k); cp.wait_for_timeout(250)
    grid = lambda: cp.evaluate("[...document.querySelectorAll('#idThemes > *')].map(e=>e.dataset.idTheme||('#'+e.textContent.trim()))")
    opn('theme'); g0 = grid()
    check('keyboard layout: no controller skins in the list', not any(str(x).startswith('pk_') for x in g0) and '#สกินจอย' not in g0, str(len(g0)))
    opn('look')
    sw = cp.evaluate("[!!document.getElementById('idBgOn'), document.getElementById('idBgOn')?.checked, !!document.getElementById('idBgOp'), !!document.getElementById('idBg')]")
    cp.locator('label:has(#idBgOn)').click(); cp.wait_for_timeout(600)
    w1 = layout_widgets()[0]
    off = cp.evaluate("[document.getElementById('idBgOn').checked, !!document.getElementById('idBgOp'), !!document.getElementById('idBg'), document.querySelectorAll('#widget-w1 .id-bg').length]")
    cp.locator('label:has(#idBgOn)').click(); cp.wait_for_timeout(600)
    w2 = layout_widgets()[0]
    on = cp.evaluate("[document.getElementById('idBgOn').checked, document.querySelectorAll('#widget-w1 .id-bg').length]")
    check('the background switch: on by default, off saves and hides the panel and its colour and opacity, on again brings them back',
          sw == [True, True, True, True] and w1.get('idBgOn') is False and off == [False, False, False, 0] and 'idBgOn' not in w2 and on == [True, 1], f'{sw} {off} {on} {w1.get("idBgOn")}')
    opn('layout'); cp.click('#idLayout [data-id-v="pad:ps"]'); cp.wait_for_timeout(700); opn('theme')
    g1 = grid(); i = g1.index('#สกินจอย') if '#สกินจอย' in g1 else -1
    check('controller layout: a "สกินจอย" heading and the 20 controller skins, before the other skins', i == 16 and g1[17:37] == list(SKINS) and g1[37] == '#สกินลวดลาย', str(g1[15:18]))
    # owner: "แสดงฉากหลัง" also in ปุ่มที่แสดง, right under ซ่อนตัวอักษรบนปุ่มจอย; the two ticks are one setting
    opn('layout')
    pos = cp.evaluate("(()=>{const rows=[...document.querySelectorAll('[data-id-sec=\"layout\"] .mk-row')];const a=rows.findIndex(r=>r.querySelector('#idPadLab')),b=rows.findIndex(r=>r.querySelector('#idBgOn2'));return [a,b,document.getElementById('idBgOn2')?.checked,document.getElementById('idBgOn').checked]})()")
    cp.locator('label:has(#idBgOn2)').click(); cp.wait_for_timeout(600)
    s1 = [layout_widgets()[0].get('idBgOn'), cp.evaluate("[document.getElementById('idBgOn2').checked, document.getElementById('idBgOn').checked, document.querySelectorAll('#widget-w1 .id-bg').length]")]
    opn('look'); cp.locator('label:has(#idBgOn)').click(); cp.wait_for_timeout(600)
    s2 = ['idBgOn' in layout_widgets()[0], cp.evaluate("[document.getElementById('idBgOn2').checked, document.getElementById('idBgOn').checked]")]
    check('"แสดงฉากหลัง" also sits right under "ซ่อนตัวอักษรบนปุ่มจอย"; ticking either one changes both and is saved',
          pos[0] >= 0 and pos[1] == pos[0] + 1 and pos[2] is True and pos[3] is True and s1 == [False, [False, False, 0]] and s2 == [False, [True, True]], f'{pos} {s1} {s2}')
    opn('theme')
    tile = cp.evaluate("""(()=>{const t=document.querySelector('#idThemes [data-id-theme="pk_tiger"] .id-host-demo');return [t.className, t.querySelectorAll('.id-pskin').length, t.querySelectorAll('.id-pad-ps').length]})()""")
    check('a controller skin tile shows the pattern on this widget\'s controller', 'id-pk-tiger' in tile[0] and tile[1] == 1 and tile[2] == 1, str(tile))
    cp.click('#idThemes [data-id-theme="pk_camo"]'); cp.wait_for_timeout(600)
    vs = cp.evaluate("[...document.querySelectorAll('#idVars [data-id-var]')].map(b=>b.dataset.idVar)")
    cp.click('#idVars [data-id-var="snow"]'); cp.wait_for_timeout(600)
    w1 = layout_widgets()[0]
    cv = cp.evaluate("(()=>{const h=document.querySelector('#widget-w1 .id-host');return [h.className,h.style.getPropertyValue('--id-body'),h.querySelectorAll('.id-pskin').length]})()")
    check('picking a controller skin and a colour set saves them and the canvas follows', w1.get('idStyle') == 'pk_camo' and w1.get('idVar') == 'snow' and vs == SKINS['pk_camo']
          and 'id-pk-camo' in cv[0] and cv[1] == '#e9edf2' and cv[2] == 1, f'{w1} {cv}')
    cp.evaluate("BP3I18N.setLang('en')"); cp.wait_for_timeout(1200)
    opn('theme')
    en = cp.evaluate("""({h:[...document.querySelectorAll('#idThemes .id-grid-head')].map(e=>e.textContent.trim()), t:document.querySelector('#idThemes [data-id-theme="pk_clear"] .pi-tile-name').textContent.trim(),
        v:[...document.querySelectorAll('#idVars [data-id-var]')].map(b=>b.textContent.trim())})""")
    opn('look'); en['bg'] = cp.evaluate("document.querySelector('label:has(#idBgOn) span').textContent.trim()")
    check('controller skins and the switch in English', en == {'h': ['Controller skins', 'Skins'], 't': 'Clear Circuit', 'v': ['Forest', 'Desert', 'Urban', 'Snow Camo'], 'bg': 'Show background'}, str(en))
    cp.evaluate("BP3I18N.setLang('th')")
    br.close()
check('no page errors', not errors, str(errors[:3]))
srv.shutdown()
print('screenshots:', SHOTS)
print('ALL PASS' if all(res) else 'SOME FAILED', f'({sum(res)}/{len(res)})')
sys.exit(0 if all(res) else 1)
