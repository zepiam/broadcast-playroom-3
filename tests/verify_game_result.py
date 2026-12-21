"""Game Result widget (wins / losses / win rate, last 10, roles), its OBS Dock module and the history page.
- store + API: win / lose / undo / role / role_add / role_edit / role_del / reset into the log / log_del, kept on disk,
  POST only from the app's own origin, bad actions refused.
- OBS page (overlay.html): total mode numbers and rate, last-10 marks with empty slots, history and rate switched off,
  roles mode rows + total row + switch, a Win pressed elsewhere shows at once (live event), all 50 styles draw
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
STY = ['glass', 'neoncat', 'mint', 'orb', 'orbmin', 'pastel', 'pixel', 'minimal', 'sticky', 'tactical', 'flip', 'catpaw', 'led', 'lcd', 'strike', 'ops', 'defuse', 'hero', 'legend', 'holo', 'esports', 'arcade', 'candy', 'ink', 'royal', 'comic', 'terminal', 'sakura', 'synth', 'chalk', 'vdark', 'vglass', 'vneon', 'vpastel', 'vhud', 'vpixel', 'vcyber', 'vfire', 'vice', 'vtoxic', 'vblood', 'vchamp', 'vsynth', 'vcarbon', 'vmoba', 'vbr', 'vretro', 'vrgb', 'vglitch', 'vchrome']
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
# ── rank: one game per session, chosen at a new day ──
check('rank: changing the rank while it is off is refused', post({'action': 'rank_set', 'idx': 3})[0] == 400)
post({'action': 'reset', 'rank': {'on': True, 'game': 'bad game!', 'cur': {'': 4}}})
check('rank: a bad game name leaves the rank off', get('/api/game-result')['rank']['on'] is False)
post({'action': 'reset', 'rank': {'on': True, 'game': 'valorant', 'cur': {'': 10, 'dps': 13, 'nope': 2}}})
rk = get('/api/game-result')['rank']
check('rank: a new day with Show rank sets the game and the starting ranks (unknown keys dropped)', rk['on'] and rk['game'] == 'valorant' and rk['cur'] == {'': 10, 'dps': 13} and rk['start'] == rk['cur'], str(rk))
for a in ['win', 'win', 'lose', 'win', 'lose', 'lose', 'win', 'win', 'win']: post({'action': a})   # 6 W 3 L, dps current
post({'action': 'rank_set', 'idx': 11})
st = get('/api/game-result'); rk = st['rank']
check('rank: up one step is kept with the wins / losses at that moment', rk['cur'][''] == 11 and rk['log'][-1] == {**rk['log'][-1], 'k': '', 'from': 10, 'to': 11, 'w': 6, 'l': 3}, str(rk['log'])[:200])
check('rank: the result that led to it gets an up arrow', st['hist'][-1].get('rk') == 1, str(st['hist'][-1]))
post({'action': 'rank_set', 'role': 'dps', 'idx': 12})
check('rank: a role keeps its own rank (down one)', get('/api/game-result')['rank']['cur']['dps'] == 12)
check('rank: a role that does not exist is refused', post({'action': 'rank_set', 'role': 'zzz', 'idx': 1})[0] == 400)
post({'action': 'reset', 'rank': {'on': True, 'game': 'apex', 'cur': {}}})
lg = get('/api/game-result/log')['log'][0]; rk = get('/api/game-result')['rank']
check('rank: the day in the log keeps the game, start → end and the steps', lg.get('game') == 'valorant' and lg.get('rank') == {'from': 10, 'to': 11} and len(lg.get('rklog', [])) == 2, str(lg)[:240])
check('rank: another game at a new day starts unranked', rk['game'] == 'apex' and rk['cur'] == {}, str(rk))
# the Rank section (rank_cfg): game and the rank now without starting a new day
post({'action': 'reset'})
rk = get('/api/game-result')['rank']
check('rank: a plain new day keeps the game and the rank', rk['on'] and rk['game'] == 'apex', str(rk))
post({'action': 'win'}); post({'action': 'win'})
post({'action': 'rank_cfg', 'game': 'sf6'})
st = get('/api/game-result'); rk = st['rank']
check('rank section: another game keeps today\'s numbers and starts its rank fresh', st['wins'] == 2 and rk['game'] == 'sf6' and rk['on'] and rk['cur'] == {} and rk['log'] == [], str(rk))
post({'action': 'rank_cfg', 'cur': {'': 5}})
rk = get('/api/game-result')['rank']
check('rank section: after games were played, a new rank is a move kept with the W / L', rk['cur'] == {'': 5} and len(rk['log']) == 1 and rk['log'][0]['w'] == 2, str(rk))
post({'action': 'undo'}); post({'action': 'undo'}); post({'action': 'reset'})
post({'action': 'rank_cfg', 'cur': {'': 7, 'nope': 3}})
rk = get('/api/game-result')['rank']
check('rank section: before any game, the rank is where today starts (no move, unknown keys dropped)', rk['cur'] == {'': 7} and rk['start'] == {'': 7} and rk['log'] == [], str(rk))
post({'action': 'rank_cfg', 'on': False})
rk = get('/api/game-result')['rank']
check('rank section: Show rank off keeps the game and rank for later', rk['on'] is False and rk['game'] == 'sf6' and rk['cur'] == {'': 7}, str(rk))
check('rank section: a bad game is refused', post({'action': 'rank_cfg', 'game': 'bad game!'})[0] == 400)
post({'action': 'reset', 'rank': {'on': True, 'game': 'valorant', 'cur': {'': 10, 'dps': 13}}})
for a in ['win', 'win', 'lose', 'win', 'lose', 'lose', 'win', 'win', 'win']: post({'action': a})   # 6 W 3 L again
post({'action': 'rank_set', 'idx': 11})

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
    rko = o.evaluate("""()=>{const b=document.querySelector('.gr-host[data-gr="g1"] .gr-box'),r=b.querySelector('.gr-rank-main');
      return r?{n:r.querySelector('.gr-rk-n').textContent,d:(r.querySelector('.gr-rk-d')||{}).textContent,emb:r.querySelectorAll('svg.gr-rk-emb').length,up:r.classList.contains('gr-rk-up'),arrow:b.querySelectorAll('.gr-hrk.up').length}:null}""")
    check('OBS: the rank shows with its emblem, the start rank and an up arrow on the mark', rko and rko['n'] == 'Gold' and rko['d'] == '3' and rko['emb'] == 2 and rko['up'] and rko['arrow'] == 1, str(rko))
    rkr = o.evaluate("[...document.querySelectorAll('.gr-host[data-gr=\"g2\"] .gr-row .gr-ck')].map(c=>(c.querySelector('.gr-rk-n')||{}).textContent||'')")
    check('OBS roles mode: a rank per role (DPS Platinum, others unranked, total row empty)', rkr == ['Unranked', 'Platinum', 'Unranked', ''], str(rkr))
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
    check('all 50 styles in both modes fill their frame and stay inside it', fit == [], str(fit)[:200])
    vt = o.evaluate("[...document.querySelectorAll('.gr-box.gr-v')].map(b=>{const r=b.getBoundingClientRect();return r.height>r.width*0.9})")
    check('the 20 tall styles draw tall (both modes)', len(vt) == 40 and all(vt), str(vt))
    vj = o.evaluate("[...document.querySelectorAll('.gr-box.gr-v')].map(b=>!!b.querySelector(':scope > .gr-vcol.gr-vj > .gr-hist') && !b.querySelector(':scope > .gr-hist'))")
    check('tall styles: the last-10 marks sit in the same frame by default', len(vj) == 40 and all(vj), str(vj))
    lay([{'id': 'vs', 'type': 'game_result', 'x': 0, 'y': 0, 'width': 300, 'height': 520, 'grStyle': 'vneon', 'grVBox': 'two'}]); o.reload()
    o.wait_for_function("document.querySelectorAll('.gr-box').length===1", timeout=20000); o.wait_for_timeout(800)
    vs = o.evaluate("(()=>{const b=document.querySelector('.gr-box');return [!!b.querySelector(':scope > .gr-hist'), !b.querySelector('.gr-vj')]})()")
    check('tall styles: "แยกกล่อง" puts the last-10 marks in a box of their own', all(vs), str(vs))
    lay([{'id': 'vb', 'type': 'game_result', 'x': 0, 'y': 0, 'width': 150, 'height': 700, 'grStyle': 'vneon', 'grVBox': 'below'}]); o.reload()
    o.wait_for_function("document.querySelectorAll('.gr-box').length===1", timeout=20000); o.wait_for_timeout(800)
    bl = o.evaluate("""(()=>{const b=document.querySelector('.gr-box'),h=b.querySelector(':scope > .gr-vcol.gr-vbl > .gr-hist'),r=document.querySelector('.gr-host').getBoundingClientRect(),br=b.getBoundingClientRect();
      if(!h) return null; const m=[...h.querySelectorAll('.gr-h')].map(x=>x.getBoundingClientRect()), col=b.querySelector('.gr-vin').getBoundingClientRect();
      return [m.length, new Set(m.map(x=>Math.round(x.top))).size, m[0].top>=col.bottom-1, br.width<=r.width+2, br.width>r.width*0.8]})()""")
    # a number that changes makes its move once
    lay([{'id': 'fx1', 'type': 'game_result', 'x': 0, 'y': 0, 'width': 460, 'height': 200, 'grStyle': 'glass', 'grNumFx': 'slam'},
         {'id': 'fx2', 'type': 'game_result', 'x': 0, 'y': 250, 'width': 460, 'height': 200, 'grStyle': 'glass', 'grNumFx': 'none'},
         {'id': 'fx3', 'type': 'game_result', 'x': 0, 'y': 500, 'width': 300, 'height': 520, 'grStyle': 'vneon', 'grNumFx': 'count'},
         {'id': 'fx4', 'type': 'game_result', 'x': 500, 'y': 0, 'width': 460, 'height': 200, 'grStyle': 'glass'}]); o.reload()
    o.wait_for_function("document.querySelectorAll('.gr-box').length===4", timeout=20000); o.wait_for_timeout(1200)
    post({'action': 'win'})
    o.wait_for_function("!!document.querySelector('.gr-host[data-gr=\"fx1\"] .gr-nfx')", timeout=5000)
    fxs = o.evaluate("""(()=>{const q=(id,c)=>[...document.querySelectorAll('.gr-host[data-gr="'+id+'"] '+c)];
      return [q('fx1','.gr-w .gr-num.gr-nfx-slam').length, q('fx1','.gr-l .gr-num.gr-nfx').length, q('fx2','.gr-nfx').length, q('fx3','.gr-w .gr-num.gr-nfx-count').length,
        q('fx4','.gr-w .gr-num.gr-nfx-pop').length, getComputedStyle(q('fx1','.gr-w .gr-num')[0]).animationName]})()""")
    check('numbers: a win makes the wins number move (slam), the losses stay still, "none" never moves, count and the default pop work', fxs[:5] == [1, 0, 0, 1, 1] and fxs[5] == 'grNfxSlam', str(fxs))
    o.wait_for_timeout(1800)
    left = o.evaluate("[document.querySelectorAll('.gr-nfx').length, document.querySelector('.gr-host[data-gr=\"fx3\"] .gr-w .gr-num').textContent]")
    check('numbers: the move ends and the number is right afterwards', left[0] == 0 and left[1] == str(get('/api/game-result')['wins']), str(left))
    post({'action': 'undo'})
    check('tall styles at 150 px: "ใต้ตัวเลข" puts the 10 marks in two rows under the numbers, filling the width', bl and bl[0] == 10 and bl[1] == 2 and all(bl[2:]), str(bl))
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
    check('settings: 50 style tiles, 6 per page, 9 pages', (tiles, shown, pages) == (50, 6, 9), f'{tiles} {shown} {pages}')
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
    app.evaluate("document.querySelector('[data-gr-style=\"vdark\"]').click()"); app.wait_for_timeout(2600)
    vb = app.evaluate("[...document.querySelectorAll('#grVBox [data-gr-vbox]')].map(b=>b.dataset.grVbox+(b.classList.contains('active')?'*':''))")
    check('settings: a tall style offers the last 10 in the same box (picked), its own box, or under the numbers', vb == ['one*', 'two', 'below'], str(vb))
    app.evaluate("document.querySelector('#grVBox [data-gr-vbox=\"two\"]').click()"); app.wait_for_timeout(2600)
    sv = [w for w in get('/api/composer/layout').get('pages', [{}])[0].get('widgets', []) if w['id'] == 'g1'][0]
    check('settings: "แยกกล่อง" is saved', sv.get('grVBox') == 'two', str(sv.get('grVBox')))
    app.evaluate("document.querySelector('[data-gr-style=\"strike\"]').click()"); app.wait_for_timeout(2600)
    check('settings: a wide style has no box choice', not app.evaluate("!!document.getElementById('grVBox')"))
    nf = app.evaluate("[...document.querySelectorAll('#grNfx [data-gr-nfx]')].map(b=>b.dataset.grNfx+(b.classList.contains('active')?'*':''))")
    check('settings: 9 number moves to pick, pop picked at first', nf == ['none', 'pop*', 'slam', 'flip', 'slide', 'glow', 'shake', 'spin', 'count'], str(nf))
    app.evaluate("document.querySelector('#grNfx [data-gr-nfx=\"flip\"]').click()")
    app.wait_for_function("!!document.querySelector('#composerCanvasStage .gr-host[data-gr=\"g1\"] .gr-nfx-flip')", timeout=3000)
    check('settings: picking a move plays it on the widget in the Composer', True)
    app.wait_for_timeout(2600)
    sv = [w for w in get('/api/composer/layout').get('pages', [{}])[0].get('widgets', []) if w['id'] == 'g1'][0]
    check('settings: the picked move is saved', sv.get('grNumFx') == 'flip', str(sv.get('grNumFx')))
    app.evaluate("document.getElementById('grNfxDemo').click()")
    n_demo = app.evaluate("document.querySelectorAll('#composerCanvasStage .gr-host[data-gr=\"g1\"] .gr-nfx-flip').length")
    check('settings: ▶ ดูเดโม plays the move on every number of the widget', n_demo >= 2, str(n_demo))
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
    rows = d.evaluate("[...document.querySelectorAll('#grDockRank .gr-dock-rk')].map(r=>r.dataset.k+':'+r.querySelector('select').value)")
    check('Dock: one compact rank row, for the role being played', rows == ['tank:-1'], str(rows))
    check('Dock: each role chip carries its small rank emblem', d.evaluate("document.querySelectorAll('#grDockRoles .rk-mini').length") == 3)
    d.click('#grDockRank .gr-dock-rk .up'); d.wait_for_timeout(600)
    check('Dock: ▲ moves the rank up one step', get('/api/game-result')['rank']['cur'].get('tank') == 0)
    d.select_option('#grDockRank .gr-dock-rk select', '5'); d.wait_for_timeout(600)
    check('Dock: the list picks a rank exactly', get('/api/game-result')['rank']['cur'].get('tank') == 5)
    d.click('#grDockLogBtn'); d.wait_for_timeout(700)
    check('Dock: today\'s rank changes (with W / L) sit in the history panel', d.evaluate("document.querySelectorAll('#grDockLog .gr-dock-rklog span').length") >= 2)
    d.click('#grDockLogBtn'); d.wait_for_timeout(200)
    d.click('#grDockReset'); d.wait_for_timeout(300)
    pan = d.evaluate("(()=>{const b=document.getElementById('grDockResetBox');return [b.hidden,!!b.querySelector('.rk-go'),b.querySelectorAll('select,input').length]})()")
    check('Dock: New day opens a short panel (only Cancel / Start, no rank choices) and changes nothing yet', pan == [False, True, 0] and get('/api/game-result')['wins'] == 6, str(pan))
    d.click('#grDockResetBox .rk-cancel'); d.wait_for_timeout(200)
    check('Dock: Cancel closes it', d.evaluate("document.getElementById('grDockResetBox').hidden") and get('/api/game-result')['wins'] == 6)
    d.click('#grDockRankBtn'); d.wait_for_timeout(300)
    rp = d.evaluate("(()=>{const b=document.getElementById('grDockRankBox');return [b.hidden,b.querySelector('.rk-cfg-on').checked,b.querySelector('.rk-cfg-game').dataset.g,[...b.querySelectorAll('.rk-cfg-row')].map(r=>r.dataset.k)]})()")
    check('Dock: 🏅 Rank opens its own panel: Show rank, the game, then the rank now per role', rp == [False, True, 'valorant', ['tank', 'dps', 'support']], str(rp))
    gp = '#grDockRankBox .rk-gp-in'
    d.click(gp); d.wait_for_timeout(150)
    full = d.evaluate("document.querySelectorAll('#grDockRankBox .rk-gp-it').length")
    def hits(q):
        d.fill(gp, q); d.wait_for_timeout(120)
        return d.evaluate("[...document.querySelectorAll('#grDockRankBox .rk-gp-it')].map(b=>b.dataset.g)")
    srch = [hits('valo')[:1], hits('ฟีฟาย')[:1], sorted(hits('cs')[:2]), hits('ml')[:1], hits('zzzz')]
    check('Dock: game search: all games on focus, then type a name, a short name or Thai to find it fast',
          full == 20 and srch == [['valorant'], ['freefire'], ['cs2', 'cs2premier'], ['mlbb'], []], f'{full} {srch}')
    d.fill(gp, 'street'); d.wait_for_timeout(120); d.press(gp, 'Enter'); d.wait_for_timeout(400)
    mo = d.evaluate("(()=>{const m=document.querySelector('.rk-modal');return m?[m.querySelector('.rk-modal-t').textContent,m.querySelector('.rk-modal-x').textContent,m.querySelector('.rk-modal-sub').textContent]:null})()")
    check('Dock: another game after games were played asks first (all scores reset), nothing changed yet',
          mo is not None and 'Street Fighter 6' in mo[0] and 'รีเซ็ตคะแนนทั้งหมด' in mo[1] and '6W 3L' in mo[2] and get('/api/game-result')['rank']['game'] == 'valorant', str(mo))
    d.click('.rk-modal-no'); d.wait_for_timeout(500)
    st = get('/api/game-result')
    check('Dock: No closes the box and goes back (same game, same scores)', not d.evaluate("!!document.querySelector('.rk-modal')") and st['rank']['game'] == 'valorant' and st['wins'] == 6
          and d.evaluate("document.querySelector('#grDockRankBox .rk-gp-in').value") == 'VALORANT', str(st['rank'])[:150])
    d.click(gp); d.fill(gp, 'street'); d.wait_for_timeout(120); d.press(gp, 'Enter'); d.wait_for_timeout(400)
    d.keyboard.press('Escape'); d.wait_for_timeout(400)
    check('Dock: Esc is the same as No', not d.evaluate("!!document.querySelector('.rk-modal')") and get('/api/game-result')['rank']['game'] == 'valorant')
    d.click(gp); d.fill(gp, 'street'); d.wait_for_timeout(120); d.press(gp, 'Enter'); d.wait_for_timeout(400)
    d.click('.rk-modal-yes'); d.wait_for_timeout(900)
    st = get('/api/game-result')
    check('Dock: Yes resets the scores (saved to the history) and switches the game',
          st['rank']['game'] == 'sf6' and st['wins'] == 0 and st['losses'] == 0 and len(get('/api/game-result/log')['log']) == 3 and d.evaluate("document.querySelector('#grDockRankBox .rk-gp-in').value") == 'Street Fighter 6', str(st['rank'])[:200])
    d.select_option('#grDockRankBox .rk-cfg-row[data-k="dps"] select', '20'); d.wait_for_timeout(600)
    check('Dock: the rank now is picked in the same panel', get('/api/game-result')['rank']['cur'].get('dps') == 20 and d.evaluate("document.querySelector('#grDockRankBox .rk-cfg-row[data-k=dps] select').value") == '20')
    d.click('#grDockRankBtn'); d.wait_for_timeout(200)
    d.click('#grDockReset'); d.wait_for_timeout(300)
    d.click('#grDockResetBox .rk-go'); d.wait_for_timeout(700)
    rk = get('/api/game-result')['rank']
    check('Dock: Start a new day (nothing played since) adds no day; the rank carries on', get('/api/game-result')['wins'] == 0 and len(get('/api/game-result/log')['log']) == 3 and rk['game'] == 'sf6' and rk['cur'].get('dps') == 20 and rk['start'].get('dps') == 20, str(rk))
    d.click('#grDockLogBtn'); d.wait_for_timeout(700)
    ses = d.evaluate("document.querySelectorAll('#grDockLog .gr-dock-ses').length")
    check('Dock: history list shows the saved days', ses == 3, str(ses))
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
    check('history page: sessions, day heading and totals', hs['ses'] == 3 and hs['days'] >= 1, str(hs))
    rkh = h.evaluate("[...document.querySelectorAll('.rk')].map(x=>x.textContent)")
    check('history page: the rank of each day (game, start ➜ end, steps)', any('VALORANT' in x and 'Gold 2' in x and '➜' in x and '▲' in x for x in rkh), str(rkh)[:300])
    h.click('.del'); h.wait_for_timeout(200)
    check('history page: one click arms delete', len(get('/api/game-result/log')['log']) == 3)
    h.click('.del.armed'); h.wait_for_timeout(800)
    check('history page: second click deletes the entry', len(get('/api/game-result/log')['log']) == 2 and h.evaluate("document.querySelectorAll('.ses').length") == 2)

    # ── own rank pictures: kept on this machine as 250 x 250 WebP, per tier or per step; delete = our drawing again ──
    import base64, io
    from PIL import Image
    def pic(color, fmt='WEBP', size=(400, 300)):
        b = io.BytesIO(); Image.new('RGBA', size, color).save(b, fmt); return b.getvalue()
    def rpost(body, origin=None):
        req = urllib.request.Request(B + '/api/rank-img', data=json.dumps(body).encode(), method='POST', headers={'Content-Type': 'application/json', 'Origin': origin or B})
        try:
            with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code, None
    w64 = lambda c: 'data:image/webp;base64,' + base64.b64encode(pic(c)).decode()
    check('pictures API: a PNG, a bad key and another site are refused', rpost({'action': 'set', 'g': 'valorant', 'k': 't3', 'data': base64.b64encode(pic('red', 'PNG')).decode()})[0] == 400
          and rpost({'action': 'set', 'g': 'valorant', 'k': 'x9', 'data': w64('red')})[0] == 400 and rpost({'action': 'set', 'g': 'valorant', 'k': 't3', 'data': w64('red')}, origin='https://evil.example')[0] == 403
          and rpost({'action': 'set', 'g': '../x', 'k': 't3', 'data': w64('red')})[0] == 400)
    c1, r1 = rpost({'action': 'set', 'g': 'valorant', 'k': 't3', 'data': w64('red')})
    fpath = tmp / 'rank_images' / 'valorant' / 't3.webp'
    raw = urllib.request.urlopen(B + '/api/rank-img/file?g=valorant&k=t3')
    check('pictures API: a WebP is kept in this machine\'s folder and served back', c1 == 200 and 't3' in r1['imgs'].get('valorant', {}) and fpath.is_file()
          and raw.headers.get('Content-Type') == 'image/webp' and raw.read()[:4] == b'RIFF', str(r1))
    post({'action': 'reset', 'rank': {'on': True, 'game': 'valorant', 'cur': {'': 9}}})   # Gold 1 (tier 3)
    lay([dict(GT, grStyle='vneon', width=300, height=520)])
    o2 = ctx.new_page(); o2.goto(B + '/overlay.html'); o2.wait_for_function("!!document.querySelector('.gr-box .gr-rk-emb')", timeout=15000); o2.wait_for_timeout(800)
    href = lambda: o2.evaluate("(document.querySelector('.gr-box .gr-rank-v .gr-rk-emb:not(.gr-rk-emb-s) image')||{getAttribute:()=>''}).getAttribute('href')")
    check('OBS: the tier picture shows for Gold 1', 'k=t3' in href(), href())
    rpost({'action': 'set', 'g': 'valorant', 'k': 's9', 'data': w64('blue')}); o2.wait_for_timeout(1500)
    check('OBS: a picture of the step itself wins over the tier picture, and the page follows at once', 'k=s9' in href(), href())
    rpost({'action': 'del', 'g': 'valorant', 'k': 's9'}); rpost({'action': 'del', 'g': 'valorant', 'k': 't3'}); o2.wait_for_timeout(1500)
    check('OBS: after delete the built-in drawing is back', href() == '' and o2.evaluate("document.querySelectorAll('.gr-box .gr-rk-emb path').length") > 2 and not fpath.exists())
    o2.close()
    # Composer: upload a file per tier, open the steps, delete
    up = tmp / 'mine.png'; up.write_bytes(pic('green', 'PNG', (600, 300)))
    cp2 = ctx.new_page(); cp2.goto(B + '/index.html'); cp2.wait_for_function("typeof openToolWindow==='function'"); cp2.wait_for_timeout(1200)
    with cp2.expect_popup() as pp: cp2.evaluate("openToolWindow('composer')")
    cm = pp.value; cm.wait_for_load_state('domcontentloaded'); cm.set_viewport_size({'width': 1500, 'height': 1000}); cm.wait_for_timeout(2500)
    cm.evaluate("ComposerStudio.selectWidget('g1'); ComposerStudio.openWidgetSettings('g1')"); cm.wait_for_timeout(1200)
    cm.evaluate("document.querySelector('[data-gr-acc=\"rkimg\"]').click()"); cm.wait_for_timeout(400)
    rows = cm.evaluate("[document.querySelector('#grRiGame .rk-gp').dataset.g, [...document.querySelectorAll('#grRankImg .gr-ri-row')].map(r=>r.dataset.riRow)]")
    check('Composer: the picture list follows the game of the day, one row per tier (highest first) and Unranked', rows[0] == 'valorant' and rows[1][0] == 't8' and rows[1][-1] == 'u0' and len(rows[1]) == 10, str(rows))
    cm.click('#grRiGame .rk-gp-in'); cm.fill('#grRiGame .rk-gp-in', 'tekk'); cm.wait_for_timeout(150)
    cm.click('#grRiGame .rk-gp-it[data-g="tekken8"]'); cm.wait_for_timeout(800)
    tk = cm.evaluate("[document.querySelector('#grRankImg .gr-ri-list').dataset.riGame, document.querySelector('#grRiGame .rk-gp-in').value]")
    check('Composer: the picture list has the same game search; clicking a game shows its ranks', tk == ['tekken8', 'TEKKEN 8'], str(tk))
    cm.click('#grRiGame .rk-gp-in'); cm.fill('#grRiGame .rk-gp-in', 'valo'); cm.press('#grRiGame .rk-gp-in', 'Enter'); cm.wait_for_timeout(800)
    with cm.expect_file_chooser() as fc: cm.click('#grRankImg [data-ri-row="t3"] .gr-ri-up')
    fc.value.set_files(str(up)); cm.wait_for_function("!!document.querySelector('#grRankImg [data-ri-row=\"t3\"] .gr-ri-del')", timeout=8000)
    with Image.open(fpath) as im: im.load(); im_fmt, im_size = im.format, im.size
    check('Composer: an uploaded PNG is made into a 250 x 250 WebP and kept', im_fmt == 'WEBP' and im_size == (250, 250), f'{im_fmt} {im_size}')
    cm.click('#grRankImg [data-ri-row="t3"] .gr-ri-more'); cm.wait_for_timeout(600)
    sub = cm.evaluate("[...document.querySelectorAll('#grRankImg .gr-ri-sub')].map(r=>r.dataset.riRow)")
    check('Composer: ▸ opens the divisions of the tier for a picture each', sub == ['s11', 's10', 's9'], str(sub))
    cm.click('#grRankImg [data-ri-row="t3"] .gr-ri-del'); cm.wait_for_timeout(1500)
    gone = [fpath.exists(), cm.evaluate("!!document.querySelector('#grRankImg [data-ri-row=t3] .gr-ri-del')"), get('/api/rank-img')]
    check('Composer: 🗑 removes the picture (built-in again)', gone[:2] == [False, False], str(gone))
    # Composer: the 🏅 Rank section of its own (game, then the rank now); the new-day panel has no rank choices
    accs = cm.evaluate("[...document.querySelectorAll('[data-gr-acc]')].map(b=>b.dataset.grAcc)")
    check('Composer: a 🏅 Rank section of its own, just before the pictures', 'rank' in accs and accs.index('rank') + 1 == accs.index('rkimg'), str(accs))
    cm.evaluate("document.querySelector('[data-gr-acc=\"rank\"]').click()"); cm.wait_for_timeout(500)
    rc = cm.evaluate("(()=>{const b=document.getElementById('grRankCfg');return [b.querySelector('.rk-cfg-on').checked,b.querySelector('.rk-cfg-game').dataset.g,b.querySelectorAll('.rk-cfg-row').length]})()")
    check('Composer: Rank section shows Show rank, the game and one rank-now row', rc[0] is True and rc[1] == 'valorant' and rc[2] >= 1, str(rc))
    post({'action': 'win'}); cm.wait_for_timeout(1500)
    if not cm.evaluate("!!document.querySelector('#grRankCfg .rk-gp-in') && document.querySelector('#grRankCfg .rk-gp-in').offsetParent !== null"):
        cm.evaluate("document.querySelector('[data-gr-acc=rank]').click()"); cm.wait_for_timeout(500)
    has_m = False
    for _try in range(4):   # the panel may redraw (live update) between typing and Enter; pick again then
        if not cm.evaluate("!!document.querySelector('#grRankCfg .rk-gp-in') && document.querySelector('#grRankCfg .rk-gp-in').offsetParent !== null"):
            cm.evaluate("document.querySelector('[data-gr-acc=rank]').click()"); cm.wait_for_timeout(500)
        cm.click('#grRankCfg .rk-gp-in'); cm.fill('#grRankCfg .rk-gp-in', 'apex'); cm.wait_for_timeout(200); cm.press('#grRankCfg .rk-gp-in', 'Enter'); cm.wait_for_timeout(900)
        has_m = cm.evaluate("!!document.querySelector('.rk-modal')")
        if has_m: break
    print('modal tries', _try + 1)
    cm.click('.rk-modal-yes'); cm.wait_for_timeout(1500)
    if not cm.evaluate("!!document.querySelector('#grRankCfg .rk-cfg-row') && document.querySelector('#grRankCfg .rk-cfg-row').offsetParent !== null"):
        cm.evaluate("document.querySelector('[data-gr-acc=rank]').click()"); cm.wait_for_timeout(500)
    cm.select_option('#grRankCfg .rk-cfg-row select', '4'); cm.wait_for_timeout(1200)
    st = get('/api/game-result'); k0 = cm.evaluate("document.querySelector('#grRankCfg .rk-cfg-row').dataset.k")
    check('Composer: the same question box here; Yes resets, then the rank now is saved as today\'s start', has_m and st['rank']['game'] == 'apex' and st['rank']['cur'].get(k0) == 4 and st['rank']['start'].get(k0) == 4 and st['wins'] == 0, str(st['rank'])[:200])
    cm.wait_for_timeout(1500)
    nd = None
    for _try in range(4):   # the settings may redraw from a live update; open the first section and press 🔄 again then
        if not cm.evaluate("!!document.getElementById('grReset') && document.getElementById('grReset').offsetParent !== null"):
            cm.evaluate("document.querySelector('[data-gr-acc=data]').click()"); cm.wait_for_timeout(600)
        cm.evaluate("document.getElementById('grReset') && document.getElementById('grReset').click()"); cm.wait_for_timeout(400)
        nd = cm.evaluate("(()=>{const b=document.getElementById('grResetBox');return b?[!b.hidden, b.querySelectorAll('select, input').length, !!b.querySelector('.rk-go')]:null})()")
        if nd and nd[0]: break
    check('Composer: New day panel has no rank choices', nd == [True, 0, True], str(nd))
    cm.evaluate("document.querySelector('#grResetBox .rk-cancel') && document.querySelector('#grResetBox .rk-cancel').click()")
    br.close()
check('no page errors', not errors, '; '.join(errors[:3]))
srv.shutdown()
print('ALL PASS' if all(res) else f'FAILED {res.count(False)} of {len(res)}')
sys.exit(0 if all(res) else 1)
