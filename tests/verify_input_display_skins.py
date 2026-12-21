"""Input Display skins (after v3.142, 16 since v3.177): drawn skins, each with its own colour sets.
- every skin and colour set draws on the OBS page, with its decoration inside the picture (nothing cut off)
- pressed keys take the pressed colour on every skin, also the many-coloured ones
- stars and drips stay in the same place when the widget is drawn again
- skins work on keyboards, pads, the arcade stick and own layouts; old widgets and unknown colour sets fall back
- settings: skins listed apart from the plain themes, picking one brings its font and key shape, colour sets saved,
  own colours still win, English names
usage: python tests/verify_input_display_skins.py"""
import json, os, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
import input_monitor as IM
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-skins-'))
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
def fake(keys=(), mouse=(), pad=None):
    with M.lock:
        M.down = set(keys); M.mdown = set(mouse); M.wheel = 0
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
SKINS = {'sk_pixel': ['blue', 'crimson', 'dungeon', 'handheld'], 'sk_stars': ['gold', 'redmoon', 'silver', 'twilight'], 'sk_stained': ['cathedral', 'emerald', 'rose', 'dusk'],
         'sk_jelly': ['strawberry', 'grape', 'muscat', 'soda'], 'sk_liquid': ['clear', 'aqua', 'frost'], 'sk_cat': ['white', 'black', 'calico', 'milktea'],
         'sk_angel': ['sky', 'pure', 'lavender', 'fallen'], 'sk_hud': ['slate', 'blackops', 'whiteout', 'nightvision'], 'sk_choco': ['milk', 'biscuit', 'matcha', 'berry'],
         'sk_macaron': ['paris', 'cotton', 'pistachio', 'tea'], 'sk_neon': ['night', 'acid', 'yellow', 'red'], 'sk_racing': ['red', 'blue', 'lime', 'stealth'],
         'sk_stylish': ['rose', 'cyber', 'light'], 'sk_ocean': ['lagoon', 'deep', 'coral'], 'sk_sakura': ['spring', 'night', 'matcha'], 'sk_gold': ['noir', 'ivory', 'emerald']}
W = lambda i, x, y, w, h, **k: {'id': i, 'type': 'input_display', 'x': x, 'y': y, 'width': w, 'height': h, **k}
CUSTOM = {'keys': [{'k': 'W', 'l': 'W', 'x': 60, 'y': 0, 'w': 60, 'h': 60}, {'k': 'A', 'l': 'A', 'x': 0, 'y': 68, 'w': 60, 'h': 60}, {'k': 'SPACE', 'l': 'SPACE', 'x': 0, 'y': 136, 'w': 190, 'h': 50}], 'mouse': {'x': 210, 'y': 0, 's': 0.8}}
# the whole picture of a skin must sit inside its view box: decorations that stick out are not cut off
INSIDE = """h => { const s = h.querySelector('svg.id-svg'), vb = s.viewBox.baseVal, b = s.getBBox();
  return [b.x >= vb.x - 0.6, b.y >= vb.y - 0.6, b.x + b.width <= vb.x + vb.width + 0.6, b.y + b.height <= vb.y + vb.height + 0.6].every(Boolean) }"""
with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(str(e)[:200])))
    # ── OBS page: every skin with every colour set, on a keyboard, both pads, the arcade stick and an own layout ──
    ws = []
    for n, (sk, vs) in enumerate(SKINS.items()):
        for j, v in enumerate(vs): ws.append(W(f'{sk}.{v}', j * 300, n * 60, 290, 56, idStyle=sk, idVar=v))
        ws += [W(f'{sk}.xbox', 1220, n * 60, 160, 56, idStyle=sk, idLayout='pad', idPad='xbox'), W(f'{sk}.ps', 1390, n * 60, 160, 56, idStyle=sk, idLayout='pad', idPad='ps'),
               W(f'{sk}.arc', 1560, n * 60, 160, 56, idStyle=sk, idLayout='pad', idPad='arcade'), W(f'{sk}.own', 1730, n * 60, 160, 56, idStyle=sk, idLayout='custom', idCustom=CUSTOM)]
    ws += [W('old', 0, 990, 290, 76, idStyle='sk_cat'), W('bad', 300, 990, 290, 76, idStyle='sk_cat', idVar='nope'), W('plain', 600, 990, 290, 76, idStyle='neon', idVar='gold'),
           W('own', 900, 990, 290, 76, idStyle='sk_stained', idCap='#123456'),
           W('nl.xbox', 1220, 990, 160, 76, idLayout='pad', idPad='xbox', idPadLab=False), W('nl.ps', 1390, 990, 160, 76, idLayout='pad', idPad='ps', idPadLab=False),
           W('nl.arc', 1560, 990, 160, 76, idLayout='pad', idPad='arcade', idPadLab=False, idStyle='sk_neon'), W('lab.xbox', 1730, 990, 160, 76, idLayout='pad', idPad='xbox')]
    save(ws)
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function(f"document.querySelectorAll('.id-host').length==={len(ws)}", timeout=20000)
    for _ in range(4): fake(keys=['W', 'SPACE', 'A'], mouse=['M1'], pad=PAD); o.wait_for_timeout(250)
    info = o.evaluate("""INSIDE => { const inside = eval(INSIDE); return [...document.querySelectorAll('.id-host')].map(h => ({ id: h.dataset.idW, cls: h.className,
        inside: inside(h), bg: h.style.getPropertyValue('--id-bg'), acc: h.style.getPropertyValue('--id-acc'), g1: h.style.getPropertyValue('--id-g1'),
        onFill: [...h.querySelectorAll('g.id-k.on > .id-cap')].map(c => getComputedStyle(c).fill), defs: !!h.querySelector('svg > defs'), n: h.querySelectorAll('svg *').length })) }""", INSIDE)
    by = {x['id']: x for x in info}
    kb = [x for x in info if '.' in x['id'] and x['id'].split('.')[1] in SKINS.get(x['id'].split('.')[0], [])]
    check('59 colour sets of 16 skins draw on the OBS page, each with its own class', len(kb) == 59 and all(f"id-sk-{x['id'].split('.')[0][3:]}" in x['cls'] for x in kb), str(len(kb)))
    sets = {}
    for x in kb: sets.setdefault(x['id'].split('.')[0], set()).add((x['bg'], x['acc']))
    check('every colour set of a skin has its own colours', all(len(v) == len(SKINS[k]) for k, v in sets.items()), str({k: len(v) for k, v in sets.items()}))
    out = [x['id'] for x in info if not x['inside']]
    check('every decoration sits inside the picture: nothing cut off, on keyboards, pads, arcade and own layouts', not out, str(out[:8]))
    rgb = lambda h: 'rgb(%d, %d, %d)' % tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    bad = [x['id'] for x in info if x['id'] != 'own' and x['onFill'] and any(f != rgb(x['acc']) for f in x['onFill'])]
    check('pressed keys take the pressed colour on every skin, also the many-coloured ones', not bad and all(x['onFill'] for x in kb), str(bad[:6]))
    pads = [x for x in info if x['id'].startswith('sk_') and x['id'].endswith(('.xbox', '.ps', '.arc', '.own'))]
    check('skins on the Xbox pad, PlayStation pad, arcade stick and own layouts', len(pads) == 64 and all('id-sk-' in x['cls'] for x in pads) and all(x['onFill'] for x in pads))
    pal = by['sk_stained.cathedral']
    own_cols = o.evaluate("""() => { const h = document.querySelector('.id-host[data-id-w="sk_macaron.paris"]'); return new Set([...h.querySelectorAll('g.id-k:not(.on) > .id-cap')].map(c => getComputedStyle(c).fill)).size }""")
    check('stained glass and macaron keys come in several colours', pal['g1'] and own_cols >= 4, f"{pal['g1']} {own_cols}")
    check('own key colour wins over the many colours', 'id-pal' not in by['own']['cls'] and not by['own']['g1'], by['own']['cls'])
    check('a widget saved without a colour set, or with an unknown one, uses the first set', by['old']['bg'] == by['sk_cat.white']['bg'] and by['bad']['bg'] == by['sk_cat.white']['bg'])
    check('a plain theme ignores a stray colour set and gets no drawing', 'id-sk' not in by['plain']['cls'] and by['plain']['bg'] == '#05060a' and not by['plain']['defs'])
    nl = o.evaluate("""() => Object.fromEntries(['nl.xbox', 'nl.ps', 'nl.arc', 'lab.xbox'].map(i => { const h = document.querySelector('.id-host[data-id-w="' + i + '"]');
      const shown = [...h.querySelectorAll('text.id-lab')].filter(e => getComputedStyle(e).display !== 'none').map(e => e.textContent);
      return [i, { circles: h.querySelectorAll('g.id-k > circle.id-cap').length, shown }] }))""")
    check('hide the letters on pad buttons: Xbox, PlayStation and arcade buttons stay as plain circles, trigger names stay',
          all(not set(nl[k]['shown']) & {'A', 'B', 'X', 'Y', '✕', '○', '□', '△', 'RB', 'LB', 'RT', 'LT'} - ({'RB', 'LB', 'RT', 'LT'} if k != 'nl.arc' else set()) for k in ('nl.xbox', 'nl.ps', 'nl.arc'))
          and nl['nl.xbox']['circles'] >= 4 and 'LT' in nl['nl.xbox']['shown'] and 'L2' in nl['nl.ps']['shown'] and nl['nl.arc']['circles'] >= 8
          and {'A', 'B', 'X', 'Y'} <= set(nl['lab.xbox']['shown']), str(nl))
    # the same picture after drawing again (stars, drips and bubbles keep their places)
    sig = "h => [...h.querySelectorAll('svg circle, svg path')].map(e => (e.getAttribute('d') || '') + (e.getAttribute('cx') || '') + (e.getAttribute('cy') || '')).join('|')"
    same = o.evaluate(f"""async () => {{ const s = {sig}; const ids = ['sk_stars.gold', 'sk_choco.milk', 'sk_jelly.soda'];
      const a = ids.map(i => s(document.querySelector('.id-host[data-id-w="' + i + '"]')));
      window.dispatchEvent(new Event('resize')); localStorage.setItem('x', '1');
      return a }}""")
    o.close()
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function(f"document.querySelectorAll('.id-host').length==={len(ws)}", timeout=20000)
    again = o.evaluate(f"""() => {{ const s = {sig}; return ['sk_stars.gold', 'sk_choco.milk', 'sk_jelly.soda'].map(i => s(document.querySelector('.id-host[data-id-w="' + i + '"]'))) }}""")
    check('stars, chocolate drips and bubbles stay in the same place each time', same == again and all(len(x) > 50 for x in same))
    o.wait_for_timeout(2000)   # short colour fades from the first draw are over by now
    inf = o.evaluate("[...document.querySelectorAll('.id-host *')].filter(e=>getComputedStyle(e).animationIterationCount==='infinite').length")
    anim = o.evaluate("document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('.id-host')).map(a=>a.transitionProperty||a.animationName||'?')")
    check('no never-ending animations, nothing moves while idle', inf == 0 and not anim, f'{inf} {anim[:5]} {len(anim)}')
    o.close()
    # ── Composer settings ──
    save([W('w1', 100, 100, 640, 240, idStyle='dark', idFont='Kanit', idShape='round', idCap='#abcdef')])
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)
    with app.expect_popup() as inf_: app.evaluate("openToolWindow('composer')")
    cp = inf_.value; cp.wait_for_load_state('domcontentloaded'); cp.set_viewport_size({'width': 1500, 'height': 1000}); cp.wait_for_timeout(2500)
    cp.evaluate("ComposerStudio.selectWidget('w1'); ComposerStudio.openWidgetSettings('w1')"); cp.wait_for_timeout(900)
    def opn(k):
        cp.evaluate("k=>{const s=document.querySelector('[data-id-sec=\"'+k+'\"]');if(!s.classList.contains('open'))s.querySelector('[data-id-acc-sec]').click()}", k); cp.wait_for_timeout(250)
    opn('theme')
    grid = cp.evaluate("[...document.querySelectorAll('#idThemes > *')].map(e=>e.dataset.idTheme||('#'+e.textContent.trim()))")
    check('16 plain themes, then a "สกินลวดลาย" heading and the 16 skins', len(grid) == 33 and grid[16] == '#สกินลวดลาย' and grid[17:] == list(SKINS), str(grid[15:19]))
    check('no colour-set row on a plain theme', not cp.evaluate("!!document.getElementById('idVars')"))
    tile = cp.evaluate("""(()=>{const t=document.querySelector('#idThemes [data-id-theme="sk_pixel"] .id-host-demo');return [t.className,t.style.getPropertyValue('--id-font')]})()""")
    check('a skin tile shows the skin with its own font', 'id-sk-pixel' in tile[0] and 'Press Start 2P' in tile[1], str(tile))
    cp.click('#idThemes [data-id-theme="sk_pixel"]'); cp.wait_for_timeout(600)
    w1 = layout_widgets()[0]
    check('picking a skin brings its own font and key shape, and its colours', w1.get('idStyle') == 'sk_pixel' and 'idFont' not in w1 and 'idShape' not in w1 and 'idCap' not in w1, str(w1))
    vs = cp.evaluate("[...document.querySelectorAll('#idVars [data-id-var]')].map(b=>[b.dataset.idVar,b.textContent.trim(),b.classList.contains('active')])")
    check('its 4 colour sets are listed, the first one chosen', [v[0] for v in vs] == SKINS['sk_pixel'] and vs[0][2] and vs[0][1] == 'น้ำเงินคลาสสิก', str(vs))
    sec = cp.evaluate("document.querySelector('[data-id-sec=\"theme\"] .mk-acc-sum').textContent")
    check('the theme card shows the skin and its colour set', sec == 'พิกเซลอาร์ต · น้ำเงินคลาสสิก', sec)
    cp.click('#idVars [data-id-var="handheld"]'); cp.wait_for_timeout(600)
    w1 = layout_widgets()[0]
    cv = cp.evaluate("(()=>{const h=document.querySelector('#widget-w1 .id-host');return [h.className,h.style.getPropertyValue('--id-bg'),h.style.getPropertyValue('--id-font'),h.querySelector('.id-bg').tagName]})()")
    check('picking a colour set saves it and the canvas follows', w1.get('idVar') == 'handheld' and cv[1] == '#2f4a1f' and 'Press Start 2P' in cv[2] and 'id-sk-pixel' in cv[0] and cv[3] == 'path', str((w1, cv)))
    opn('look')
    cp.select_option('#idFont', 'Kanit'); cp.wait_for_timeout(400)
    cp.evaluate("(()=>{const e=document.getElementById('idAcc');e.value='#ff0000';e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))})()"); cp.wait_for_timeout(400)
    w1 = layout_widgets()[0]
    cv = cp.evaluate("(()=>{const h=document.querySelector('#widget-w1 .id-host');return [h.style.getPropertyValue('--id-acc'),h.style.getPropertyValue('--id-font'),h.style.getPropertyValue('--id-bg')]})()")
    check('own font and own colours still work on a skin', w1.get('idFont') == 'Kanit' and w1.get('idAcc') == '#ff0000' and cv[0] == '#ff0000' and 'Kanit' in cv[1] and cv[2] == '#2f4a1f', str(cv))
    opn('theme')
    cp.click('#idThemes [data-id-theme="sk_cat"]'); cp.wait_for_timeout(600)
    w1 = layout_widgets()[0]
    check('another skin: the colour set and own colours reset, own font kept when the skin has none of its own',
          w1.get('idStyle') == 'sk_cat' and 'idVar' not in w1 and 'idAcc' not in w1, str(w1))
    cp.click('#idThemes [data-id-theme="neon"]'); cp.wait_for_timeout(600)
    check('back to a plain theme: no drawing, no colour-set row', 'id-sk' not in cp.evaluate("document.querySelector('#widget-w1 .id-host').className") and not cp.evaluate("!!document.getElementById('idVars')"))
    cp.click('#idThemes [data-id-theme="sk_angel"]'); cp.wait_for_timeout(600)
    opn('layout')
    no_box = not cp.evaluate("!!document.getElementById('idPadLab')")
    # games run as administrator: one switch for the app (test runs start the key reader without asking Windows)
    cp.wait_for_timeout(500)
    a0 = cp.evaluate("[document.getElementById('idAdmin')?.checked, document.getElementById('idAdminSt')?.textContent]")
    cp.locator('label:has(#idAdmin)').click(); cp.wait_for_timeout(800)
    a_off = cp.evaluate("[document.getElementById('idAdmin').checked, document.getElementById('idAdminSt').textContent]")
    cfg_off = json.loads(launch_dev._input_settings_file().read_text(encoding='utf-8')).get('admin')
    cp.locator('label:has(#idAdmin)').click()
    cp.wait_for_function("document.getElementById('idAdminSt').textContent.includes('ทำงานอยู่')", timeout=20000)
    a1 = cp.evaluate("[document.getElementById('idAdmin').checked, document.getElementById('idAdminSt').textContent]")
    opn('theme'); opn('layout'); cp.wait_for_timeout(600)
    a2 = cp.evaluate("[document.getElementById('idAdmin').checked, document.getElementById('idAdminSt').textContent]")
    cp.locator('label:has(#idAdmin)').click(); cp.wait_for_timeout(800)
    a3 = cp.evaluate("[document.getElementById('idAdmin').checked, document.getElementById('idAdminSt').textContent]")
    check('the administrator switch is on by default, unticks and saves, starts the key reader, stays after redraw, and switches off',
          a0[0] is True and 'Windows จะถามสิทธิ์' in (a0[1] or '') and a_off[0] is False and 'ปิดอยู่' in a_off[1] and cfg_off is False and a1[0] is True and a2[0] is True and 'ทำงานอยู่' in a2[1]
          and a3[0] is False and IM.elevated.status()['state'] == 'off' and 'admin' not in w1, f'{a0} {a_off} {cfg_off} {a1} {a2} {a3}')
    cp.click('#idLayout [data-id-v="pad:xbox"]'); cp.wait_for_timeout(600); opn('layout')
    cp.locator('label:has(#idPadLab)').click(); cp.wait_for_timeout(600)
    w1 = layout_widgets()[0]
    pad_no_admin = not cp.evaluate("!!document.getElementById('idAdmin')")
    hid = cp.evaluate("(()=>{const h=document.querySelector('#widget-w1 .id-host');return [h.classList.contains('id-nolab'),[...h.querySelectorAll('.id-flab')].every(e=>getComputedStyle(e).display==='none')]})()")
    cp.locator('label:has(#idPadLab)').click(); cp.wait_for_timeout(600)
    w2 = layout_widgets()[0]
    check('the hide-letters box shows only for pads, saves, and the canvas follows', no_box and pad_no_admin and w1.get('idPadLab') is False and hid == [True, True] and 'idPadLab' not in w2, f'{no_box} {hid} {w2.get("idPadLab")}')
    cp.evaluate("BP3I18N.setLang('en')"); cp.wait_for_timeout(1200)
    opn('theme')
    en = cp.evaluate("""({h:[...document.querySelectorAll('#idThemes .id-grid-head')].pop().textContent.trim(), l:document.querySelector('.id-var-lab').textContent.trim(),
        t:document.querySelector('#idThemes [data-id-theme="sk_angel"] .pi-tile-name').textContent.trim(), v:[...document.querySelectorAll('#idVars [data-id-var]')].map(b=>b.textContent.trim())})""")
    check('skins in English', en == {'h': 'Skins', 'l': 'Skin colours', 't': 'Angel', 'v': ['Sky Blue', 'Pure White', 'Lavender', 'Shadow Wings']}, str(en))
    cp.evaluate("BP3I18N.setLang('th')"); cp.wait_for_timeout(400)
    # ── the key editor draws own layouts with the skin too ──
    save([W('e1', 100, 100, 400, 240, idStyle='sk_cat', idVar='black', idLayout='custom', idCustom=CUSTOM)])
    ed = ctx.new_page(); ed.goto(B + '/input_layout_editor.html?w=e1'); ed.wait_for_timeout(2500)
    ec = ed.evaluate("[...document.querySelectorAll('.id-host-demo')].map(h=>h.className).join(' ')")
    check('the key editor draws the skin', 'id-sk-cat' in ec, ec[:120])
    br.close()
check('no page errors', not errors, str(errors[:3]))
srv.shutdown()
print('ALL PASS' if all(res) else 'SOME FAILED', f'({sum(res)}/{len(res)})')
sys.exit(0 if all(res) else 1)
