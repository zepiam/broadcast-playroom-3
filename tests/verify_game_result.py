"""Game Result widget (wins / losses / win rate, last 10, roles), its OBS Dock module and the history page.
- store + API: win / lose / undo / role / role_add / role_edit / role_del / reset into the log / log_del, kept on disk,
  POST only from the app's own origin, bad actions refused.
- OBS page (overlay.html): total mode numbers and rate, last-10 marks with empty slots, history and rate switched off,
  roles mode rows + total row + switch, a Win pressed elsewhere shows at once (live event), all 30 styles draw
  inside their frame, nothing animates forever.
- Composer settings: 30 style tiles on pages, picking a style saves it, Win in the settings counts.
- Dock: the module shows only while the OBS scene's page has a Game Result widget; Win / Lose / Undo update the numbers;
  New day needs two presses; role chips in roles mode; the show / hide switch hides the widget; history list.
- history page: days, sessions, totals, delete; no page errors anywhere.
usage: python tests/verify_game_result.py"""
import json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev, game_result_store
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
tmp = Path(tempfile.mkdtemp(prefix='bp3-gameresult-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.game_result.path_fn = lambda: tmp / 'game_result.json'; launch_dev.game_result._d = None
STY = ['glass', 'neoncat', 'mint', 'orb', 'orbmin', 'pastel', 'pixel', 'minimal', 'sticky', 'tactical', 'flip', 'catpaw', 'led', 'lcd', 'strike', 'ops', 'defuse', 'hero', 'legend', 'holo', 'esports', 'arcade', 'candy', 'ink', 'royal', 'comic', 'terminal', 'sakura', 'synth', 'chalk']
def lay(widgets, pages2=None):
    pages = [{'id': 'p1', 'name': 'หน้า 1', 'widgets': widgets}, {'id': 'p2', 'name': 'หน้า 2', 'widgets': pages2 or []}]
    launch_dev.save_layout({'activePageId': 'p1', 'pages': pages})
GT = {'id': 'g1', 'type': 'game_result', 'x': 100, 'y': 100, 'width': 520, 'height': 300, 'grStyle': 'glass'}
GR = {'id': 'g2', 'type': 'game_result', 'x': 700, 'y': 100, 'width': 520, 'height': 300, 'grStyle': 'tactical', 'grMode': 'roles'}
lay([GT, GR])
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def post(body, origin=None):
    req = urllib.request.Request(B + '/api/game-result', data=json.dumps(body).encode(), method='POST', headers={'Content-Type': 'application/json', 'Origin': origin or B})
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, None
def get(path): return json.loads(urllib.request.urlopen(B + path).read())

# ── store + API ──
for a in ['win', 'win', 'lose']: post({'action': a})
st = get('/api/game-result')
check('API: 2 wins 1 loss, 67%', (st['wins'], st['losses'], st['rate']) == (2, 1, 67), str(st)[:120])
post({'action': 'undo'}); st = get('/api/game-result')
check('undo takes back the last result', (st['wins'], st['losses']) == (2, 0))
post({'action': 'role', 'role': 'dps'}); post({'action': 'lose'})
st = get('/api/game-result'); dps = [r for r in st['roles'] if r['id'] == 'dps'][0]
check('a result counts for the current role', st['role'] == 'dps' and (dps['w'], dps['l']) == (0, 1), str(dps))
s2, added = post({'action': 'role_add', 'name': 'FLEX', 'icon': 'star'})
fid = [r for r in added['roles'] if r['name'] == 'FLEX'][0]['id']
post({'action': 'role_edit', 'role': fid, 'name': 'FLEX 2', 'icon': 'bolt'})
st = get('/api/game-result'); fx = [r for r in st['roles'] if r['id'] == fid][0]
check('role add and rename', (fx['name'], fx['icon']) == ('FLEX 2', 'bolt'), str(fx))
post({'action': 'role_del', 'role': fid})
check('role delete', not any(r['id'] == fid for r in get('/api/game-result')['roles']))
check('history holds the last results (W W L)', [h['r'] for h in get('/api/game-result')['hist']] == ['W', 'W', 'L'])
check('POST from another site is refused', post({'action': 'win'}, origin='https://evil.example')[0] in (400, 403))
check('an unknown action is refused', post({'action': 'nuke'})[0] == 400)
post({'action': 'reset'})
lg = get('/api/game-result/log'); st = get('/api/game-result')
check('reset: the day goes into the log and counting starts at zero', len(lg['log']) == 1 and lg['log'][0]['wins'] == 2 and lg['log'][0]['losses'] == 1 and (st['wins'], st['losses']) == (0, 0), str(lg)[:160])
check('reset with nothing played adds no log entry', (post({'action': 'reset'}), len(get('/api/game-result/log')['log']))[1] == 1)
again = game_result_store.GameResultStore(lambda: tmp / 'game_result.json')
check('kept on disk (a fresh store reads the log back)', len(again.log()['log']) == 1)
for a in ['win', 'win', 'lose', 'win', 'lose', 'lose', 'win', 'win', 'win']: post({'action': a})   # 6 W 3 L, dps current

with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1920, 'height': 1080}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(pg.url.split('/')[-1] + ': ' + str(e)[:200])))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1500)

    # ── OBS page ──
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("document.querySelectorAll('.gr-box').length===2", timeout=15000); o.wait_for_timeout(800)
    t = o.evaluate("""()=>{const b=document.querySelector('.gr-host[data-gr="g1"] .gr-box');const n=[...b.querySelectorAll('.gr-num')].map(x=>x.textContent);
      return {n,rate:b.querySelector('.gr-rv').textContent,marks:b.querySelectorAll('.gr-h').length,w:b.querySelectorAll('.gr-h-w').length,l:b.querySelectorAll('.gr-h-l').length,e:b.querySelectorAll('.gr-h-e').length}}""")
    check('total mode: 6 and 3, 67%', t['n'] == ['6', '3'] and t['rate'] == '67%', str(t))
    check('last 10: 10 marks, 6 W 3 L 1 empty', (t['marks'], t['w'], t['l'], t['e']) == (10, 6, 3, 1), str(t))
    r = o.evaluate("""()=>{const b=document.querySelector('.gr-host[data-gr="g2"] .gr-box');return {rows:[...b.querySelectorAll('.gr-row:not(.gr-tot) .gr-name')].map(x=>x.textContent),
      tot:[...b.querySelectorAll('.gr-tot b')].map(x=>x.textContent),cur:b.querySelectorAll('.gr-cur i').length,dps:[...b.querySelectorAll('.gr-row')][1].querySelector('.gr-cw b').textContent}}""")
    check('roles mode: one row per role and a total row', r['rows'] == ['TANK', 'DPS', 'SUPPORT'] and r['tot'][:2] == ['6', '3'], str(r))
    check('roles mode: counts for DPS and the current-role dot', r['dps'] == '6' and r['cur'] == 1, str(r))
    post({'action': 'win'})
    o.wait_for_function("document.querySelector('.gr-host[data-gr=\"g1\"] .gr-num').textContent==='7'", timeout=4000)
    check('a Win from the Dock shows on OBS at once', True)
    post({'action': 'undo'}); o.wait_for_timeout(600)
    # history / rate / total switched off
    lay([dict(GT, grShowHist=False, grShowRate=False, grFont='Mitr'), dict(GR, grShowTotal=False, grTextPct=70, grHistPct=170, grHWB='#1d4ed8', grHLB='#facc15', grHWT='#ffffff', grHLT='#111111')])
    o.reload(); o.wait_for_function("document.querySelectorAll('.gr-box').length===2", timeout=15000); o.wait_for_timeout(600)
    off = o.evaluate("""()=>({hist:!!document.querySelector('.gr-host[data-gr="g1"] .gr-hist'),rate:!!document.querySelector('.gr-host[data-gr="g1"] .gr-rate'),
      tot:!!document.querySelector('.gr-host[data-gr="g2"] .gr-tot'),pct:!!document.querySelector('.gr-host[data-gr="g2"] .gr-cp')})""")
    check('switches: last 10, Winrate and total can be hidden', not off['hist'] and not off['rate'] and not off['tot'] and off['pct'], str(off))
    ratio = o.evaluate("(()=>{const b=document.querySelector('.gr-host[data-gr=\"g2\"] .gr-box');return parseFloat(getComputedStyle(b.querySelector('.gr-tbl')).fontSize)/parseFloat(getComputedStyle(b).fontSize)})()")
    check('text size 70%: the text inside is 0.7 of the frame scale', abs(ratio - 0.7) < 0.02, str(ratio))
    hs = o.evaluate("""(()=>{const b=document.querySelector('.gr-host[data-gr="g2"] .gr-box'),h=b.querySelector('.gr-hist'),w=h.querySelector('.gr-h-w'),l=h.querySelector('.gr-h-l');
      return [parseFloat(getComputedStyle(h).fontSize)/parseFloat(getComputedStyle(b).fontSize),getComputedStyle(w).backgroundColor,getComputedStyle(w).color,getComputedStyle(l).backgroundColor,getComputedStyle(l).color]})()""")
    check('last-10 marks: own size (170 % x 70 % text) and own background / letter colours for win and loss on OBS',
          abs(hs[0] - 1.19) < 0.03 and hs[1:] == ['rgb(29, 78, 216)', 'rgb(255, 255, 255)', 'rgb(250, 204, 21)', 'rgb(17, 17, 17)'], str(hs))
    ff = o.evaluate("[...document.querySelectorAll('.gr-box')].map(b=>getComputedStyle(b).getPropertyValue('--gf').trim()+'|'+getComputedStyle(b.querySelector('.gr-lab,.gr-name')).fontFamily)")
    check('font: a picked font shows on OBS; empty = the style font', ff[0].startswith("'Mitr'") and 'Mitr' in ff[0].split('|')[1] and 'Mitr' not in ff[1], str(ff))
    # every style, both modes, inside the frame
    ws = []
    for i, s in enumerate(STY):
        for j, m in enumerate(('total', 'roles')):
            ws.append({'id': f's{i}{m}', 'type': 'game_result', 'x': (i % 4) * 480, 'y': (i // 4) * 180, 'width': 460, 'height': 170, 'grStyle': s, 'grMode': m})
    lay(ws); o.reload(); o.wait_for_function(f"document.querySelectorAll('.gr-box').length==={len(ws)}", timeout=20000); o.wait_for_timeout(1500)
    fit = o.evaluate("""()=>[...document.querySelectorAll('.gr-host')].map(h=>{const b=h.querySelector('.gr-box').getBoundingClientRect(),r=h.getBoundingClientRect();
      return [h.dataset.gr,b.width>r.width*0.5||b.height>r.height*0.5,b.left>=r.left-3&&b.right<=r.right+3&&b.top>=r.top-3&&b.bottom<=r.bottom+3]}).filter(x=>!(x[1]&&x[2]))""")
    check('all 30 styles in both modes fill their frame and stay inside it', fit == [], str(fit)[:200])
    inf = o.evaluate("document.getAnimations().filter(a=>a.effect&&a.effect.getTiming().iterations===Infinity).length + [...document.querySelectorAll('.gr-host *')].filter(n=>getComputedStyle(n).animationIterationCount==='infinite'&&getComputedStyle(n).animationName!=='none').length")
    check('nothing on the OBS page animates forever', inf == 0, str(inf))
    no_url = 'url(' not in (ROOT / 'src' / 'composer_widget_themes.css').read_text(encoding='utf-8').split('Game Result (type game_result)')[1]
    check('Game Result CSS loads no outside files', no_url)

    # ── Composer settings ──
    lay([GT, GR])
    app.evaluate("openToolWindow('composer')"); app.wait_for_function("!!document.querySelector('#composerCanvasStage .gr-host[data-gr=\"g1\"]')", timeout=15000); app.wait_for_timeout(600)
    app.evaluate("ComposerStudio.selectWidget('g1'); ComposerStudio.openWidgetSettings('g1')"); app.wait_for_timeout(1200)
    tiles = app.evaluate("document.querySelectorAll('#grStyleGrid .gr-style-tile').length")
    shown = app.evaluate("[...document.querySelectorAll('#grStyleGrid .gr-style-tile')].filter(x=>x.style.display!=='none').length")
    pages = app.evaluate("document.querySelectorAll('#grPager .pi-page-btn').length")
    check('settings: 30 style tiles, 6 per page, 5 pages', (tiles, shown, pages) == (30, 6, 5), f'{tiles} {shown} {pages}')
    fo = app.evaluate("(()=>{const s=document.getElementById('grTFont');return s?[s.options[0].value,s.options[0].textContent,s.options.length]:null})()")
    check('settings: font list starts with the style font, then more fonts', fo and fo[0] == '' and fo[1] == 'ตามสไตล์' and fo[2] > 20, str(fo))
    hx = app.evaluate("['grHistPct','grHWB','grHLB','grHWT','grHLT','grHBgReset','grHTxReset'].map(id=>!!document.getElementById(id)).concat([!!document.querySelector('[data-gr-acc=\"hist\"]')])")
    check('settings: a last-10 section with size, background and letter colours for win / loss, each with a reset', all(hx), str(hx))
    app.evaluate("document.querySelector('[data-gr-acc=\"hist\"]').click()"); app.wait_for_timeout(200)
    app.evaluate("(()=>{const s=document.getElementById('grHistPct');s.value='200';s.dispatchEvent(new Event('input'));s.dispatchEvent(new Event('change'));const c=document.getElementById('grHLB');c.value='#00ff00';c.dispatchEvent(new Event('input'));c.dispatchEvent(new Event('change'))})()"); app.wait_for_timeout(2600)
    sv = [w for w in get('/api/composer/layout').get('pages', [{}])[0].get('widgets', []) if w['id'] == 'g1'][0]
    check('settings: the mark size and a mark colour are saved', sv.get('grHistPct') == 200 and sv.get('grHLB') == '#00ff00', f"{sv.get('grHistPct')} {sv.get('grHLB')}")
    app.evaluate("document.getElementById('grHBgReset').click()"); app.wait_for_timeout(2600)
    sv = [w for w in get('/api/composer/layout').get('pages', [{}])[0].get('widgets', []) if w['id'] == 'g1'][0]
    check('settings: ↺ puts the mark background back to the style', 'grHLB' not in sv and 'grHWB' not in sv, str(sv.get('grHLB')))
    app.evaluate("document.querySelector('[data-gr-acc=\"style\"]')?.click()"); app.wait_for_timeout(200)
    app.evaluate("document.querySelector('#grPager [data-gr-goto=\"2\"]').click()"); app.wait_for_timeout(200)
    # the owner's app text setting at 140 %: the style pictures stay inside their tiles (that setting once made them spill)
    app.evaluate("window.BP3UiText && window.BP3UiText.setMode('xlarge')"); app.wait_for_timeout(3000)
    spill = app.evaluate("""[...document.querySelectorAll('#grStyleGrid .gr-tile-stage')].filter(h=>h.offsetParent).map(h=>{const b=h.querySelector('.gr-box');return [h.closest('[data-gr-style]').dataset.grStyle,b.offsetWidth<=h.clientWidth+1&&b.offsetHeight<=h.clientHeight+1]}).filter(x=>!x[1])""")
    check('style tiles at the 140 % app text size: every picture stays inside its tile', spill == [], str(spill))
    app.evaluate("window.BP3UiText && window.BP3UiText.setMode('normal')"); app.wait_for_timeout(300)
    app.evaluate("document.querySelector('[data-gr-style=\"strike\"]').click()"); app.wait_for_timeout(2600)
    saved = [w for w in get('/api/composer/layout').get('pages', [{}])[0].get('widgets', []) if w['id'] == 'g1']
    check('picking a style saves it', saved and saved[0].get('grStyle') == 'strike', str(saved[0].get('grStyle') if saved else None))
    w0 = get('/api/game-result')['wins']
    app.evaluate("document.querySelector('[data-gr-acc=\"data\"]')?.click()"); app.wait_for_timeout(200)
    if not app.evaluate("!!document.getElementById('grWin') && document.getElementById('grWin').offsetParent"):
        app.evaluate("document.querySelector('[data-gr-acc=\"data\"]')?.click()"); app.wait_for_timeout(200)
    app.evaluate("document.getElementById('grWin').click()"); app.wait_for_timeout(700)
    check('Win in the settings counts', get('/api/game-result')['wins'] == w0 + 1)
    post({'action': 'undo'})

    # ── Dock ──
    lay([GT, GR])
    d = ctx.new_page(); d.goto(B + '/dock.html'); d.wait_for_timeout(2500)
    vis = lambda: d.evaluate("getComputedStyle(document.getElementById('mod_game_result')).display!=='none'")
    check('Dock: module shows when the page has a Game Result', vis())
    num = lambda: d.evaluate("[document.getElementById('grDockW').textContent,document.getElementById('grDockL').textContent,document.getElementById('grDockR').textContent]")
    check('Dock: numbers and rate', num() == ['6', '3', '67%'], str(num()))
    d.click('#grDockWin'); d.wait_for_timeout(500)
    check('Dock: Win adds one', num()[0] == '7' and get('/api/game-result')['wins'] == 7, str(num()))
    d.click('#grDockLose'); d.wait_for_timeout(500)
    check('Dock: Lose adds one', num()[1] == '4', str(num()))
    d.click('#grDockUndo'); d.wait_for_timeout(500); d.click('#grDockUndo'); d.wait_for_timeout(500)
    check('Dock: Undo takes them back', num()[:2] == ['6', '3'], str(num()))
    chips = d.evaluate("[...document.querySelectorAll('#grDockRoles [data-gr-role]')].map(b=>b.dataset.grRole+(b.classList.contains('active')?'*':''))")
    check('Dock: role chips (roles mode widget), current one marked', chips == ['tank', 'dps*', 'support'], str(chips))
    d.click('#grDockRoles [data-gr-role="tank"]'); d.wait_for_timeout(500)
    check('Dock: picking a role sets the current role', get('/api/game-result')['role'] == 'tank')
    d.click('#grDockReset'); d.wait_for_timeout(300)
    check('Dock: one press of New day does nothing yet', get('/api/game-result')['wins'] == 6 and d.evaluate("document.getElementById('grDockReset').classList.contains('armed')"))
    d.click('#grDockReset'); d.wait_for_timeout(600)
    check('Dock: second press starts a new day', get('/api/game-result')['wins'] == 0 and len(get('/api/game-result/log')['log']) == 2)
    d.click('#grDockLogBtn'); d.wait_for_timeout(700)
    ses = d.evaluate("document.querySelectorAll('#grDockLog .gr-dock-ses').length")
    check('Dock: history list shows the saved days', ses == 2, str(ses))
    togg = d.evaluate("[...document.querySelectorAll('#grDockVis [data-gr-vis]')].map(b=>b.dataset.grVis)")
    check('Dock: a show / hide switch per Game Result', togg == ['g1', 'g2'], str(togg))
    d.click('#grDockVis [data-gr-vis="g1"]'); d.wait_for_timeout(1500)
    hid = [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == 'g1'][0].get('hidden')
    check('Dock: the switch hides the widget on the Overlay', hid is True, str(hid))
    md = lambda: d.evaluate("[...document.querySelectorAll('#grDockVis [data-gr-modew]')].map(b=>b.dataset.grModew+':'+b.dataset.mode+(b.classList.contains('on')?'*':''))")
    check('Dock: a W/L | Role switch per Game Result, the set mode marked', md() == ['g1:total*', 'g1:roles', 'g2:total', 'g2:roles*'], str(md()))
    d.click('#grDockVis [data-gr-modew="g1"][data-mode="roles"]'); d.wait_for_timeout(1800)
    gm = lambda i: [w for w in json.loads(urllib.request.urlopen(B + '/api/composer/layout').read())['pages'][0]['widgets'] if w['id'] == i][0].get('grMode')
    check('Dock: Role switches the widget to role mode (saved)', gm('g1') == 'roles' and md()[:2] == ['g1:total', 'g1:roles*'], f"{gm('g1')} {md()}")
    d.click('#grDockVis [data-gr-modew="g2"][data-mode="total"]'); d.wait_for_timeout(1800)
    check('Dock: W/L switches back to the totals', gm('g2') in (None, 'total') and gm('g1') == 'roles', f"{gm('g2')}")
    try: o.wait_for_function("!!document.querySelector('.composer-widget[data-id=\"g2\"] .gr-m-total')", timeout=5000); obs_m = True
    except Exception: obs_m = False
    check('Dock: the OBS page follows the mode switch (g1 is hidden above, g2 now W/L)', obs_m)
    lay([], [GT])   # the scene's page (p1) has no Game Result
    d.wait_for_timeout(2500)
    check('Dock: module hidden when the OBS page has no Game Result', not vis())
    launch_dev.obs_connection.scene = {'name': 'Game', 'sources': [{'source_name': 'BP3', 'is_pinned': True, 'pinned_page': 'p2'}]}
    d.wait_for_timeout(2500)
    check('Dock: follows the page the OBS scene uses (page 2 has one)', vis())
    launch_dev.obs_connection.scene = {}

    # ── history page ──
    h = ctx.new_page(); h.goto(B + '/game_result_log.html'); h.wait_for_function("document.querySelectorAll('.ses').length>=2", timeout=8000)
    hs = h.evaluate("({ses:document.querySelectorAll('.ses').length,days:document.querySelectorAll('.dayhead').length,g:document.getElementById('sGames').textContent,w:document.getElementById('sW').textContent,r:document.getElementById('sR').textContent})")
    check('history page: sessions, day heading and totals', hs['ses'] == 2 and hs['days'] >= 1 and hs['g'] == '12' and hs['w'] == '8' and hs['r'] == '67%', str(hs))
    h.click('.del'); h.wait_for_timeout(200)
    check('history page: one click arms delete', len(get('/api/game-result/log')['log']) == 2)
    h.click('.del.armed'); h.wait_for_timeout(800)
    check('history page: second click deletes the entry', len(get('/api/game-result/log')['log']) == 1 and h.evaluate("document.querySelectorAll('.ses').length") == 1)
    br.close()
check('no page errors', not errors, '; '.join(errors[:3]))
srv.shutdown()
print('ALL PASS' if all(res) else f'FAILED {res.count(False)} of {len(res)}')
sys.exit(0 if all(res) else 1)
